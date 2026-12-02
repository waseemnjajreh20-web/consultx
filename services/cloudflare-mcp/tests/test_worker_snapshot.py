import base64
import copy
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import worker_snapshot as ws


ACCOUNT = "a" * 32
DEPLOYMENT = "10000000-0000-4000-8000-000000000000"
BLUE = "20000000-0000-4000-8000-000000000000"
GREEN = "30000000-0000-4000-8000-000000000000"


def responses():
    script = f"scripts/{ws.WORKER}"
    deployment = {
        "id": DEPLOYMENT, "created_on": "2025-01-01T00:00:00Z", "strategy": "percentage",
        "versions": [{"version_id": BLUE, "percentage": 70}, {"version_id": GREEN, "percentage": 30}],
    }
    fixture = {
        f"{script}/deployments?per_page=10": {"deployments": [deployment]},
        f"workers/{ws.WORKER}": {"id": "fixture-worker-id", "name": ws.WORKER},
        f"{script}/script-settings": {"logpush": False},
        f"{script}/subdomain": {"enabled": True},
        f"services/{ws.WORKER}/environments/production/routes?show_zonename=true": [],
        f"domains?service={ws.WORKER}&environment=production": [],
        f"{script}/schedules": {"schedules": []},
        f"{script}/secrets": [{"name": "TEST_BINDING", "type": "secret_text"}],
    }
    for version in (BLUE, GREEN):
        fixture[f"workers/{ws.WORKER}/versions/{version}?include=modules"] = {
            "id": version, "main_module": "main.js", "compatibility_date": "2025-01-01",
            "bindings": [{"name": "TEST_BINDING", "type": "secret_text"}],
            "modules": [
                {"name": "main.js", "content_type": "application/javascript+module",
                 "content_base64": base64.b64encode(f"export default '{version}'".encode()).decode()},
                {"name": "data.bin", "content_type": "application/octet-stream", "content_base64": "AP8="},
            ],
        }
    return fixture


class WorkerSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / "snapshot.json"
        self.fixture = responses()
        self.calls = []

        def read(path):
            self.calls.append(path)
            return copy.deepcopy(self.fixture[path])

        self.export = ws.capture(ACCOUNT, read)

    def test_split_capture_reopens_exact_modules_and_permissions(self):
        active = f"scripts/{ws.WORKER}/deployments?per_page=10"
        self.assertEqual((self.calls[0], self.calls[-1]), (active, active))
        for path in self.fixture:
            self.assertEqual(self.calls.count(path), 1 if "/versions/" in path else 2)
        manifest, digest = ws.save(self.output, ACCOUNT, self.export)
        self.assertEqual(ws.verify(self.output, ACCOUNT, digest), manifest)
        self.assertEqual(manifest["deployment_id"], DEPLOYMENT)
        self.assertEqual(manifest["traffic"], {BLUE: 70, GREEN: 30})
        self.assertEqual(manifest["versions"][GREEN]["modules"]["data.bin"]["sha256"], ws.digest(bytes([0, 255])))
        self.assertNotEqual(manifest["versions"][BLUE]["modules"]["main.js"]["sha256"],
                            manifest["versions"][GREEN]["modules"]["main.js"]["sha256"])
        self.assertEqual(manifest["versions"][BLUE]["review_bindings"], self.export["settings_before"]["secrets"])
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)
        with self.assertRaises(FileExistsError):
            ws.save(self.output, ACCOUNT, self.export)
        self.assertEqual(ws.verify(self.output, ACCOUNT, digest), manifest)
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    def test_single_version_and_fractional_traffic(self):
        row = self.export["history_before"][0]
        row["versions"][0]["percentage"] = 99.99
        row["versions"][1]["percentage"] = 0.01
        self.assertEqual(ws.traffic(row), {BLUE: 99.99, GREEN: 0.01})
        row["versions"] = [{"version_id": BLUE, "percentage": 100}]
        self.export["history_after"] = copy.deepcopy(self.export["history_before"])
        del self.export["versions"][GREEN]
        self.assertEqual(ws.manifest(self.export, ACCOUNT)["traffic"], {BLUE: 100})

    def test_capture_refuses_drift(self):
        shifted = copy.deepcopy(self.export["history_before"])
        shifted[0]["versions"] = [{"version_id": BLUE, "percentage": 30}, {"version_id": GREEN, "percentage": 70}]
        variants = [("history_after", [{"id": GREEN, "versions": self.export["history_before"][0]["versions"]}]),
                    ("history_after", shifted),
                    ("settings_after", {**self.export["settings_after"], "subdomain": {"enabled": False}})]
        for key, value in variants:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "changed"):
                ws.save(self.output, ACCOUNT, {**self.export, key: value})
        self.assertFalse(self.output.exists())

    def test_zero_percent_version_is_retained_for_recovery(self):
        for key in ("history_before", "history_after"):
            self.export[key][0]["versions"] = [
                {"version_id": BLUE, "percentage": 100}, {"version_id": GREEN, "percentage": 0}
            ]
        snapshot, checksum = ws.save(self.output, ACCOUNT, self.export)
        self.assertEqual(snapshot["traffic"], {BLUE: 100, GREEN: 0})
        self.assertIn(GREEN, ws.verify(self.output, ACCOUNT, checksum)["versions"])

    def test_incomplete_or_invalid_traffic_is_rejected(self):
        for versions in ([], [{"version_id": BLUE, "percentage": 70}],
                         [{"version_id": BLUE, "percentage": 101}, {"version_id": GREEN, "percentage": -1}],
                         [{"version_id": BLUE, "percentage": 70}, {"version_id": BLUE, "percentage": 30}],
                         [{"version_id": "unversioned", "percentage": 100}]):
            with self.subTest(versions=versions), self.assertRaises(ValueError):
                ws.traffic({"id": DEPLOYMENT, "versions": versions})
        with self.assertRaisesRegex(ValueError, "Incomplete set"):
            ws.save(self.output, ACCOUNT, {**self.export, "versions": {BLUE: self.export["versions"][BLUE]}})

    def test_incomplete_modules_and_secret_values_are_rejected(self):
        original = self.export["versions"][BLUE]
        for changes in ({"id": GREEN}, {"main_module": "absent.js"}, {"modules": original["modules"] * 2},
                        {"modules": [{**original["modules"][0], "content_base64": "?"}]},
                        {"bindings": [{"name": "TEST_BINDING", "type": "secret_text", "text": "test-only"}]},
                        {"env": {"TEST_BINDING": {"type": "secret_text", "text": "test-only"}}}):
            with self.subTest(changed=list(changes)), self.assertRaises(ValueError):
                ws.version_manifest(BLUE, {**original, **changes})

    def test_independent_digest_detects_rewritten_content(self):
        _, original = ws.save(self.output, ACCOUNT, self.export)
        self.export["versions"][GREEN]["modules"][0]["content_base64"] = "WA=="
        altered = self.output.with_name("altered.json")
        ws.save(altered, ACCOUNT, self.export)
        with self.assertRaisesRegex(ValueError, "expected manifest"):
            ws.verify(altered, ACCOUNT, original)
        with self.assertRaisesRegex(ValueError, "format or account"):
            ws.verify(self.output, "b" * 32, original)
        with self.output.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(ValueError, "expected manifest"):
            ws.verify(self.output, ACCOUNT, original)

    def test_target_identity_and_scope(self):
        for settings in (self.export["settings_before"], self.export["settings_after"]):
            settings["worker"]["name"] += "-staging"
        with self.assertRaisesRegex(ValueError, "identity"):
            ws.save(self.output, ACCOUNT, self.export)
        with patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": ""}):
            with self.assertRaisesRegex(ValueError, "read access"):
                ws.cloudflare_reader(ACCOUNT)
        self.assertFalse(self.output.exists())

    def test_authenticated_reader_uses_get_and_follows_page_counts(self):
        replies = [
            {"success": True, "result": ["first"], "result_info": {"page": 1, "total_pages": 2, "total_count": 2}},
            {"success": True, "result": ["second"], "result_info": {"page": 2, "total_pages": 2, "total_count": 2}},
        ]
        path = f"domains?service={ws.WORKER}&environment=production"
        with patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": "fixture-only"}), patch.object(ws, "build_opener") as opener:
            call = opener.return_value.open
            call.side_effect = [io.BytesIO(json.dumps(body).encode()) for body in replies]
            self.assertEqual(ws.cloudflare_reader(ACCOUNT)(path), ["first", "second"])
            self.assertIsInstance(opener.call_args.args[0], ws.NoRedirect)
            requests = [args.args[0] for args in call.call_args_list]
            self.assertEqual([r.get_method() for r in requests], ["GET", "GET"])
            self.assertEqual([r.full_url for r in requests],
                             [f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/workers/{path}{suffix}"
                              for suffix in ("", "&page=2")])
