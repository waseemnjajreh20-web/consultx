"""Exercise live local HTTP requests with two isolated synthetic identities."""
import hashlib
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import secrets
from threading import Thread
import unittest

import test_consultation
from private_consultation_http import handler_for


class PrivateConsultationHTTPTests(unittest.TestCase):
    def setUp(self):
        fixture = test_consultation.ConsultationTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.tokens = {key: secrets.token_urlsafe(32) for key in ("project-a", "project-b")}
        grants = {hashlib.sha256(token.encode()).hexdigest(): frozenset({key})
                  for key, token in self.tokens.items()}
        projects = {key: {**fixture.project, "description": key} for key in self.tokens}
        handler = handler_for(grants, projects, fixture.corpus, fixture.originals, [fixture.entry])
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, project_id, identity=None, **extra):
        headers = {"Content-Type": "application/json"}
        if identity is not None:
            headers["Authorization"] = f"Bearer {self.tokens[identity]}"
        payload = {"project_id": project_id, "question": "ما متطلبات المخارج؟", **extra}
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request("POST", "/consult", json.dumps(payload), headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read()), response.getheader("Cache-Control")
        finally:
            connection.close()

    def test_two_identities_retrieve_only_their_project(self):
        for allowed, denied in [("project-a", "project-b"), ("project-b", "project-a")]:
            with self.subTest(allowed=allowed):
                status, body, cache = self.request(allowed, allowed)
                self.assertEqual(status, 200)
                self.assertEqual(body["project"]["description"], allowed)
                self.assertEqual(body["evidence"][0]["pdf_page"], 1)
                self.assertEqual(cache, "no-store")
                self.assertEqual(self.request(denied, allowed)[:2],
                                 self.request("unknown", allowed)[:2])
                self.assertEqual(self.request(denied, allowed)[:2], (404, {"error": "NOT_FOUND"}))

    def test_anonymous_and_invalid_credentials_are_rejected(self):
        self.tokens["invalid"] = secrets.token_urlsafe(32)
        for identity in (None, "invalid"):
            self.assertEqual(self.request("project-a", identity)[:2],
                             (401, {"error": "AUTHENTICATION_REQUIRED"}))

    def test_request_cannot_override_edition_or_forge_client_identity(self):
        for field in ({"edition": "2018"}, {"principal": "project-b"}):
            self.assertEqual(self.request("project-a", "project-a", **field)[:2],
                             (400, {"error": "INVALID_REQUEST"}))

    def test_large_request_is_rejected(self):
        self.assertEqual(self.request("project-a", "project-a", question="x" * 9000)[0], 413)
