# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The control plane names the commit it runs, to a signed-in user only.

CI's e2e job runs this against the quickstart it built from this commit
(F44-069, Q55):

- `GET /health` answers `{"status": "ok"}` and nothing else, to anyone;
- `GET /version` without a sign-in is refused (401) and does not name it;
- signed in, `GET /version` names this commit.

    python3 scripts/check_api_version.py <api base URL> <expected commit>

The username and password come from CULPRIT_E2E_USERNAME and
CULPRIT_E2E_PASSWORD, never argv. Standard library only. Exit 0 when all
three hold, 1 when one does not, 2 when the API cannot be reached.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request


def request(url: str, body: dict | None = None, token: str | None = None) -> tuple[int, str]:
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace")


def main(base: str, commit: str) -> int:
    try:
        status, health = request(f"{base}/health")
    except OSError as err:
        print(f"check_api_version: {base}/health could not be reached: {err}", file=sys.stderr)
        return 2
    problems = []
    print(f"GET /health: {status} {health}")
    if status != 200 or json.loads(health) != {"status": "ok"}:
        problems.append('GET /health does not answer {"status": "ok"} alone')

    status, anonymous = request(f"{base}/version")
    print(f"GET /version, not signed in: {status}")
    if status != 401 or commit in anonymous:
        problems.append(f"GET /version without a sign-in answered {status}, not 401")

    credentials = {
        "username": os.environ["CULPRIT_E2E_USERNAME"],
        "password": os.environ["CULPRIT_E2E_PASSWORD"],
    }
    status, login = request(f"{base}/auth/login", credentials)
    if status != 200:
        problems.append(f"signing in answered {status}")
    else:
        token = json.loads(login)["access_token"]
        status, version = request(f"{base}/version", token=token)
        print(f"GET /version, signed in: {status} {version}")
        if status != 200 or json.loads(version).get("commit") != commit:
            problems.append(f"GET /version, signed in, does not name {commit}")

    for problem in problems:
        print(f"check_api_version: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_api_version.py <api base URL> <expected commit>")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
