"""Capture and independently reopen a private ConsultX Worker control-plane snapshot."""

import argparse
import base64
import binascii
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


WORKER = "consultx-engineering-mcp"
FORMAT = "consultx-worker-snapshot-v1"
UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def cloudflare_reader(account):
    require(re.fullmatch("[0-9a-f]{32}", account), "Expected a Cloudflare account ID.")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    require(token, "Existing Cloudflare read access is required in CLOUDFLARE_API_TOKEN.")
    opener = build_opener(NoRedirect())

    def page(path):
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/workers/{path}"
        endpoint = path.partition("?")[0]
        request = Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        try:
            with opener.open(request, timeout=30) as response:
                body = json.load(response)
        except HTTPError as error:
            raise ValueError(f"Cloudflare read failed for {endpoint} (HTTP {error.code}).") from None
        except URLError:
            raise ValueError(f"Cloudflare connection failed for {endpoint}.") from None
        require(body.get("success") is True and "result" in body, f"Incomplete Cloudflare response for {endpoint}.")
        return body["result"], body.get("result_info") or {}

    def read(path):
        result, info = page(path)
        if not isinstance(result, list):
            return result  # Deployment history is deliberately limited to one page.
        rows = list(result)
        seen = set()
        total = info.get("total_count")
        while True:
            cursor = (info.get("cursors") or {}).get("after") or info.get("cursor")
            if cursor:
                continuation = urlencode({"cursor": cursor})
            elif info.get("page", 1) < info.get("total_pages", 1):
                continuation = urlencode({"page": info.get("page", 1) + 1})
            else:
                break
            require(continuation not in seen, "Cloudflare collection pagination did not advance.")
            seen.add(continuation)
            following, info = page(path + ("&" if "?" in path else "?") + continuation)
            require(isinstance(following, list), "Cloudflare collection page is incomplete.")
            rows.extend(following)
        require(total is None or len(rows) == total, "Cloudflare collection count mismatch.")
        return rows

    return read


def traffic(deployment):
    require(isinstance(deployment, dict) and UUID.fullmatch(str(deployment.get("id"))),
            "Missing Cloudflare deployment ID.")
    require(isinstance(deployment.get("versions"), list) and deployment["versions"],
            "Missing deployment traffic.")
    weights = {}
    for item in deployment["versions"]:
        version = item["version_id"]
        percentage = item["percentage"]
        require(isinstance(version, str) and UUID.fullmatch(version) and version not in weights,
                "Invalid or duplicate deployment version ID.")
        require(type(percentage) in (float, int) and 0 <= percentage <= 100, "Invalid traffic percentage.")
        weights[version] = percentage
    require(sum(Decimal(str(weight)) for weight in weights.values()) == 100, "Traffic must total 100%.")
    return weights


def state(read):
    script = f"scripts/{WORKER}"
    settings = {
        "worker": read(f"workers/{WORKER}"),
        "settings": read(f"{script}/script-settings"),
        "subdomain": read(f"{script}/subdomain"),
        "routes": read(f"services/{WORKER}/environments/production/routes?show_zonename=true"),
        "domains": read(f"domains?service={WORKER}&environment=production"),
        "schedules": read(f"{script}/schedules")["schedules"],
        "secrets": [{"name": item["name"], "type": item["type"]} for item in read(f"{script}/secrets")],
    }
    for key in ("routes", "domains", "schedules", "secrets"):
        settings[key] = sorted(settings[key], key=encoded)
    return settings


def history(read):
    rows = read(f"scripts/{WORKER}/deployments?per_page=10")["deployments"]
    require(isinstance(rows, list) and rows, "No current deployment returned.")
    # Keep the operational record without author emails or free-form annotations.
    return [{key: row[key] for key in ("id", "created_on", "strategy", "versions")} for row in rows]


def capture(account, read):
    started = timestamp()
    before = history(read)
    weights = traffic(before[0])
    settings = state(read)
    versions = {version: read(f"workers/{WORKER}/versions/{version}?include=modules")
                for version in sorted(weights)}
    final_settings = state(read)
    after = history(read)
    return {
        "format": FORMAT, "account": account, "started_utc": started, "finished_utc": timestamp(),
        "history_before": before, "history_after": after, "settings_before": settings,
        "settings_after": final_settings, "versions": versions,
    }


def check_settings(settings):
    worker = settings["worker"]
    require(worker["name"] == WORKER and isinstance(worker["id"], str) and worker["id"].strip(),
            "Worker identity mismatch.")
    require(isinstance(settings["settings"], dict) and type(settings["subdomain"]["enabled"]) is bool,
            "Missing Worker settings.")
    for field in ("routes", "domains", "schedules", "secrets"):
        require(isinstance(settings[field], list), f"Missing Worker configuration for {field}.")
    require(all(item.get("environment") == "production" and item.get("service") == WORKER
                and item.get("hostname") for item in settings["domains"]), "Unexpected custom domain.")
    require(all(item.get("pattern") for item in settings["routes"]), "Missing zone route.")
    require(all(item.get("cron") for item in settings["schedules"]), "Missing schedule.")
    require(all(set(item) == {"name", "type"} and item["name"] and item["type"]
                for item in settings["secrets"]), "Invalid secret inventory.")


def version_manifest(version_id, version):
    require(version.get("id") == version_id, "Pinned Cloudflare version ID mismatch.")
    date.fromisoformat(version["compatibility_date"])
    require(isinstance(version.get("bindings"), list) or isinstance(version.get("env"), dict),
            "Missing version binding inventory.")
    # Cloudflare omits secret values on reads. Refuse to archive an export
    # containing secret material even if it came from a different exporter.
    env = version.get("env")
    named = version.get("bindings")
    if named is None:
        named = [{**binding, "name": name} for name, binding in env.items()]
    names = {binding["name"] for binding in named}
    require(len(names) == len(named), "Duplicate version binding.")
    if env is not None:
        require(isinstance(env, dict) and names == set(env), "Inconsistent version binding names.")
        for binding in named:
            require({**env[binding["name"]], "name": binding["name"]} == binding,
                    "Inconsistent version binding settings.")
    for binding in named:
        if binding["type"] in ("secret_text", "secret_key"):
            require(not {"text", "key_base64", "key_jwk"}.intersection(binding),
                    "Secret material found in a version binding.")
    modules = {}
    for module in version["modules"]:
        name = module["name"]
        require(isinstance(name, str) and name and name not in modules and module.get("content_type"),
                "Invalid or duplicate Worker module.")
        try:
            raw = base64.b64decode(module["content_base64"], validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid base64 Worker module.") from None
        modules[name] = {"type": module["content_type"], "bytes": len(raw), "sha256": digest(raw)}
    require(version.get("main_module") in modules, "Missing entry module for pinned Worker version.")
    review = [{"name": item["name"], "type": item["type"]} for item in named
              if item["type"] not in ("plain_text", "json")]
    features = [key for key in ("assets", "containers", "package_dependencies", "migrations", "migration_tag")
                if version.get(key)]
    return {"sha256": digest(encoded(version)), "modules": modules,
            "review_bindings": review, "review_features": features}


def manifest(export, account):
    require(export["format"] == FORMAT and export["account"] == account
            and re.fullmatch("[0-9a-f]{32}", account), "Unexpected snapshot format or account.")
    first, last = export["history_before"][0], export["history_after"][0]
    weights = traffic(first)
    require(first["id"] == last["id"] and weights == traffic(last), "Active deployment changed during capture.")
    settings = export["settings_before"]
    check_settings(settings)
    require(settings == export["settings_after"], "Worker settings changed during capture.")
    require(set(export["versions"]) == set(weights), "Incomplete set of serving versions.")
    versions = {key: version_manifest(key, value) for key, value in export["versions"].items()}
    return {
        "format": FORMAT, "account": account, "worker": WORKER, "worker_id": settings["worker"]["id"],
        "deployment_id": first["id"], "traffic": weights, "versions": versions,
        "export_sha256": digest(encoded(export)),
    }


def verify(path, account, expected):
    require(re.fullmatch("[0-9a-f]{64}", expected), "Expected an independently retained SHA-256.")
    raw = path.read_bytes()
    archive = json.loads(raw)
    actual = manifest(archive["export"], account)
    require(digest(encoded(actual)) == expected and encoded({"manifest": actual, "export": archive["export"]}) == raw,
            "Snapshot differs from the expected manifest.")
    return actual


def save(path, account, export):
    computed = manifest(export, account)
    expected = digest(encoded(computed))
    # Reopen the exact private file before publishing it. A concurrent capture
    # or an existing backup can never be overwritten.
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        with tempfile.NamedTemporaryFile(dir=staging, delete=False) as stream:
            stream.write(encoded({"manifest": computed, "export": export}))
            stream.flush()
            os.fsync(stream.fileno())
            temporary = Path(stream.name)
        verified = verify(temporary, account, expected)
        os.link(temporary, path)
    return verified, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("capture", "verify"):
        command = commands.add_parser(name)
        command.add_argument("account", help="expected 32-character Cloudflare account ID")
        command.add_argument("path", type=Path, help="snapshot in approved private storage")
        if name == "verify":
            command.add_argument("sha256", help="manifest digest saved independently at capture")
    args = parser.parse_args()
    if args.command == "capture":
        reader = cloudflare_reader(args.account)
        snapshot, expected = save(args.path, args.account, capture(args.account, reader))
    else:
        expected = args.sha256
        snapshot = verify(args.path, args.account, expected)
    print(json.dumps({"manifest_sha256": expected, "worker": WORKER, "deployment_id": snapshot["deployment_id"],
                      "traffic": snapshot["traffic"], "scope": "worker control-plane snapshot"}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, IndexError, OSError) as error:
        sys.exit(f"Snapshot failed: {error}")
