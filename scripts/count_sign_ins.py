# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Every sign-in a job made, from the api's access log, against the limit (F44-133).

Sign-in (`POST /auth/login`) is limited to ten a minute. The e2e job signs
in from the browser journeys, the agent's test and the verified-fix spec,
and a step added in batch 6b pushed the agent's sign-in over the limit
(429). This reads `docker compose logs api` on stdin and prints each
sign-in's time and status, the total, and the most in any 60 seconds.

Exit 0 when no sign-in was refused and no 60 seconds held more than the
limit; 1 when one was, or did; 2 when the log holds no request at all (the
stack never answered, so nothing was counted). Standard library only.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from datetime import datetime

#: POST /auth/login's limit (api/app/auth/router.py), per minute.
LIMIT = 10
WINDOW_S = 60.0
PATHS = {"/auth/login", "/api/auth/login"}


def sign_ins(lines: Iterable[str]) -> tuple[list[tuple[datetime, int]], int]:
    """Each sign-in's time and status, and how many access lines were read."""
    found: list[tuple[datetime, int]] = []
    requests = 0
    for line in lines:
        start = line.find("{")
        if start < 0:
            continue
        try:
            entry = json.loads(line[start:])
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("event") != "http_request":
            continue
        requests += 1
        if entry.get("method") == "POST" and entry.get("path") in PATHS:
            stamp = datetime.fromisoformat(str(entry["timestamp"]).replace("Z", "+00:00"))
            found.append((stamp, int(entry.get("status_code", 0))))
    return sorted(found), requests


def busiest_minute(times: list[datetime]) -> int:
    """The most sign-ins inside any 60 seconds."""
    most, first = 0, 0
    for last, at in enumerate(times):
        while (at - times[first]).total_seconds() >= WINDOW_S:
            first += 1
        most = max(most, last - first + 1)
    return most


def main(lines: Iterable[str]) -> int:
    found, requests = sign_ins(lines)
    if requests == 0:
        print("count_sign_ins: no access line in the log; nothing was counted", file=sys.stderr)
        return 2
    for at, status in found:
        print(f"  {at.isoformat()}  POST /auth/login  {status}")
    refused = [at for at, status in found if status == 429]
    most = busiest_minute([at for at, _ in found])
    print(
        f"{len(found)} sign-in(s); at most {most} in any {WINDOW_S:.0f} s "
        f"(limit {LIMIT}); {len(refused)} refused with 429"
    )
    if refused or most > LIMIT:
        print("count_sign_ins: the job met the sign-in limit", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.stdin))
