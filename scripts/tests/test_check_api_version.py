# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""scripts/check_api_version.py, the e2e step for Q55, against a stand-in API:
red on the API before Q55 (the commit in GET /health, no GET /version), green
on the API as ruled."""

import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import check_api_version

COMMIT = "665bd2e3d37ba00065392c804a6f6e263e23b882"
TOKEN = "a-token"


def _serve(routes):
    class Handler(http.server.BaseHTTPRequestHandler):
        def _answer(self) -> None:
            signed_in = self.headers.get("Authorization") == f"Bearer {TOKEN}"
            status, body = routes(self.command, self.path, signed_in)
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self._answer()

        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self._answer()

        def log_message(self, *args) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _login(method, path):
    if method == "POST" and path == "/auth/login":
        return 200, {"access_token": TOKEN}
    return None


def before_q55(method, path, signed_in):
    if path == "/health":
        return 200, {"status": "ok", "version": "0.1.0", "commit": COMMIT}
    return _login(method, path) or (404, {"detail": "Not Found"})


def as_ruled(method, path, signed_in):
    if path == "/health":
        return 200, {"status": "ok"}
    if path == "/version":
        if not signed_in:
            return 401, {"detail": "missing bearer token"}
        return 200, {"version": "0.1.0", "commit": COMMIT}
    return _login(method, path) or (404, {"detail": "Not Found"})


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    monkeypatch.setenv("CULPRIT_E2E_USERNAME", "admin")
    monkeypatch.setenv("CULPRIT_E2E_PASSWORD", "not-a-real-password")


@pytest.mark.parametrize(("api", "expected"), [(before_q55, 1), (as_ruled, 0)])
def test_the_step_holds_the_ruling(api, expected) -> None:
    server = _serve(api)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        assert check_api_version.main(base, COMMIT) == expected
    finally:
        server.shutdown()


def test_an_api_it_cannot_reach_could_not_run() -> None:
    assert check_api_version.main("http://127.0.0.1:9", COMMIT) == 2
