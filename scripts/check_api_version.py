# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Without a sign-in, the control plane names no version and no commit.

CI's e2e job runs this against the quickstart it built from this commit
(F44-069, Q55):

- `GET /health` answers `{"status": "ok"}` and nothing else, to anyone;
- `GET /version` without a sign-in is refused (401) and does not name the
  commit.

That, signed in, `GET /version` names this commit is read by the agent's
end-to-end test (cli/cmd/culprit/agent_e2e_test.go) with the admin session
it already holds: this script signs in nowhere, so it adds nothing to the
job's sign-ins, which are limited to ten a minute (F44-133).

    python3 scripts/check_api_version.py <api base URL> <expected commit>

Standard library only. Exit 0 when both hold, 1 when one does not, 2 when
the API cannot be reached.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request


def request(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.status, response.read().decode("utf-8")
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

    for problem in problems:
        print(f"check_api_version: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_api_version.py <api base URL> <expected commit>")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
