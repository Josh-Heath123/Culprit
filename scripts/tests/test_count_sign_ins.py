# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""scripts/count_sign_ins.py, which counts the e2e job's sign-ins against the
limit of ten a minute (F44-133), on access lines shaped as the api writes
them."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import count_sign_ins


def line(second: int, path: str = "/auth/login", status: int = 200, method: str = "POST") -> str:
    entry = {
        "event": "http_request",
        "method": method,
        "path": path,
        "status_code": status,
        "timestamp": f"2026-12-09T10:{second // 60:02d}:{second % 60:02d}.000000Z",
    }
    return "api-1  | " + json.dumps(entry)


def test_ten_in_a_minute_is_within_the_limit() -> None:
    lines = [line(s * 5) for s in range(10)] + [line(3, path="/version", method="GET")]
    assert count_sign_ins.main(lines) == 0


def test_eleven_in_a_minute_is_over_it() -> None:
    assert count_sign_ins.main([line(s * 5) for s in range(11)]) == 1


def test_a_refused_sign_in_fails_whatever_the_count() -> None:
    assert count_sign_ins.main([line(0), line(30, status=429)]) == 1


def test_sign_ins_spread_over_minutes_are_counted_per_minute() -> None:
    # 20 sign-ins, one every 7 seconds: at most 9 in any 60 seconds.
    lines = [line(s * 7) for s in range(20)]
    assert count_sign_ins.busiest_minute([at for at, _ in count_sign_ins.sign_ins(lines)[0]]) == 9
    assert count_sign_ins.main(lines) == 0


def test_a_log_with_no_request_could_not_count() -> None:
    assert count_sign_ins.main(["Attaching to api-1", ""]) == 2
