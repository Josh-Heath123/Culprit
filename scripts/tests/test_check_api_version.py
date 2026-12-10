# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""scripts/check_api_version.py, the e2e step for Q55, against a stand-in API:
red on the API before Q55 (the commit in GET /health, no GET /version), green
on the API as ruled; and it never signs in, because the job's sign-ins are
limited to ten a minute and the agent's test needs its own (F44-133)."""

import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import check_api_version

COMMIT = "665bd2e3d37ba00065392c804a6f6e263e23b882"


def _serve(routes, seen: list[str]):
    class Handler(http.server.BaseHTTPRequestHandler):
        def _answer(self) -> None:
            seen.append(f"{self.command} {self.path}")
            status, body = routes(self.command, self.path)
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


def before_q55(method, path):
    if path == "/health":
        return 200, {"status": "ok", "version": "0.1.0", "commit": COMMIT}
    if method == "POST" and path == "/auth/login":
        return 200, {"access_token": "a-token"}
    return 404, {"detail": "Not Found"}


def as_ruled(method, path):
    if path == "/health":
        return 200, {"status": "ok"}
    if path == "/version":
        return 401, {"detail": "missing bearer token"}
    if method == "POST" and path == "/auth/login":
        return 200, {"access_token": "a-token"}
    return 404, {"detail": "Not Found"}


def _run(api) -> tuple[int, list[str]]:
    seen: list[str] = []
    server = _serve(api, seen)
    try:
        return check_api_version.main(f"http://127.0.0.1:{server.server_address[1]}", COMMIT), seen
    finally:
        server.shutdown()


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    # Present, as they are in the e2e job, so a script that signs in could.
    monkeypatch.setenv("CULPRIT_E2E_USERNAME", "admin")
    monkeypatch.setenv("CULPRIT_E2E_PASSWORD", "not-a-real-password")


@pytest.mark.parametrize(("api", "expected"), [(before_q55, 1), (as_ruled, 0)])
def test_the_step_holds_the_ruling(api, expected) -> None:
    assert _run(api)[0] == expected


def test_the_step_signs_in_nowhere() -> None:
    # F44-133: a sign-in here met the agent test's inside the login
    # limit's minute (429). The signed-in read is the agent test's.
    assert not [request for request in _run(as_ruled)[1] if "/auth/login" in request]


def test_an_api_it_cannot_reach_could_not_run() -> None:
    assert check_api_version.main("http://127.0.0.1:9", COMMIT) == 2
