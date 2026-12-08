# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The e2e seeds say what today's walk writes (F44-099).

The seeds under tests/data/investigations/ were recorded from real walks and
then outlived the sentence they carry: "Culprit cannot yet re-run an
investigation after a change", shown beside a panel that says `culprit verify`
does. A walk records an unverified rubric criterion with the reason in
cli/internal/isolate/isolate.go; every seed that records one says the same.
"""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
SEEDS = sorted((ROOT / "api/tests/data/investigations").glob("*.json"))


def _what_the_walk_writes() -> str:
    source = (ROOT / "cli/internal/isolate/isolate.go").read_text(encoding="utf-8")
    found = re.findall(r'Verified: model\.Criterion\{Reason: "([^"]+)"\}', source)
    assert len(found) == 1, f"expected one unverified reason in isolate.go, found {found}"
    return found[0]


def _verified_reasons(node: object):
    if isinstance(node, dict):
        verified = node.get("verified")
        if isinstance(verified, dict) and verified.get("holds") is False:
            yield verified.get("reason")
        for value in node.values():
            yield from _verified_reasons(value)
    elif isinstance(node, list):
        for value in node:
            yield from _verified_reasons(value)


def test_every_seed_says_what_the_walk_writes_of_an_unverified_fix() -> None:
    expected = _what_the_walk_writes()
    stale = {
        seed.name: reason
        for seed in SEEDS
        for reason in _verified_reasons(json.loads(seed.read_text(encoding="utf-8")))
        if reason != expected
    }
    assert SEEDS, "no seeds found"
    assert not stale, f"seeds whose unverified reason is not {expected!r}: {stale}"
