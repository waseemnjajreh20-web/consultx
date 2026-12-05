"""Loopback-only acceptance harness for the private ConsultX knowledge workflow."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re

from consultation import consult

MAX_BODY = 8192
PROJECT_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")


def handler_for(grants, projects, corpus, originals, entries):
    """Bind server-owned project settings and grants to the request handler."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/consult":
                self.reply(404, {"error": "NOT_FOUND"})
                return

            authorization = self.headers.get_all("Authorization", [])
            token = re.fullmatch(r"Bearer ([A-Za-z0-9_-]{43,128})", authorization[0]) if len(authorization) == 1 else None
            digest = hashlib.sha256(token[1].encode("ascii")).hexdigest() if token else None
            allowed = grants.get(digest)
            if allowed is None:
                self.reply(401, {"error": "AUTHENTICATION_REQUIRED"})
                return

            lengths = self.headers.get_all("Content-Length", [])
            if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,5}", lengths[0]):
                self.reply(400, {"error": "INVALID_REQUEST"})
                return
            length = int(lengths[0])
            if not 0 < length <= MAX_BODY:
                self.reply(413, {"error": "BODY_SIZE_OUT_OF_RANGE"})
                return
            try:
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict) or payload.keys() != {"project_id", "question"}:
                    raise ValueError
                project_id, question = payload["project_id"], payload["question"]
                if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(project_id):
                    raise ValueError
                if not isinstance(question, str) or not question.strip() or len(question) > 4000:
                    raise ValueError
            except (ValueError, OSError):
                self.reply(400, {"error": "INVALID_REQUEST"})
                return

            if project_id not in allowed or project_id not in projects:
                self.reply(404, {"error": "NOT_FOUND"})
                return
            try:
                result = consult({**projects[project_id], "question": question}, entries, corpus, originals)
            except (OSError, ValueError, KeyError, TypeError):
                self.reply(500, {"error": "PRIVATE_SOURCE_UNAVAILABLE"})
                return
            self.reply(200, result)

        def setup(self):
            self.request.settimeout(5)
            super().setup()

    return Handler


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grants", type=Path, required=True,
                        help="Private JSON mapping SHA-256 token digests to project IDs")
    parser.add_argument("--projects", type=Path, required=True)
    parser.add_argument("--reviewed-excerpts", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--originals", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    projects = load_json(args.projects)
    grants = load_json(args.grants)
    if not isinstance(projects, dict) or any(not PROJECT_ID.fullmatch(key)
                                             or not isinstance(value, dict)
                                             for key, value in projects.items()):
        parser.error("Invalid project configuration")
    if not isinstance(grants, dict) or any(
        not re.fullmatch(r"[0-9a-f]{64}", digest) or not isinstance(ids, list)
        or any(not isinstance(project_id, str) or project_id not in projects for project_id in ids)
        for digest, ids in grants.items()
    ):
        parser.error("Invalid grant configuration")
    handler = handler_for({digest: frozenset(ids) for digest, ids in grants.items()},
                          projects, args.corpus, args.originals, load_json(args.reviewed_excerpts))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
