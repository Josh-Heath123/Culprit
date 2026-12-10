# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Every recipe a user runs has a one-line summary in `just --list` (F44-080).

`just --list`, what `just` alone prints, shows one line per recipe: the
comment line directly above it. Here that was often the tail of a longer
comment ("directly.", "a regression becomes the new expectation."), another
recipe's comment, or nothing. Every public recipe now carries a
`[doc("…")]` attribute, which is the line `just --list` shows whatever the
comments above it say. CI has no `just`, so this reads the justfile itself.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JUSTFILE = ROOT / "justfile"

#: The longest summary, so `just --list` stays one readable line.
LONGEST = 80

RECIPE = re.compile(r"^@?(?P<name>[A-Za-z0-9_][A-Za-z0-9_-]*)(?:\s[^:=]*)?:(?!=)")
DOC = re.compile(r"""^\[doc\((?P<q>["'])(?P<text>.*)(?P=q)\)\]$""")


def recipes() -> dict[str, list[str]]:
    """Each recipe's name, with the attribute lines directly above it."""
    lines = JUSTFILE.read_text(encoding="utf-8").split("\n")
    found: dict[str, list[str]] = {}
    for i, line in enumerate(lines):
        if line[:1] in ("", "#", "[", " ", "\t") or line.startswith(("set ", "export ", "alias ")):
            continue
        match = RECIPE.match(line)
        if not match:
            continue
        attributes, j = [], i - 1
        while j >= 0 and lines[j].startswith("["):
            attributes.append(lines[j])
            j -= 1
        found[match["name"]] = attributes
    return found


def is_private(name: str, attributes: list[str]) -> bool:
    return name.startswith("_") or "[private]" in attributes


def test_the_parser_finds_the_recipes() -> None:
    # A parser that found nothing would pass every test below.
    assert {"default", "lint", "test", "quickstart", "e2e", "self-check"} <= set(recipes())


def test_every_recipe_a_user_runs_has_a_one_line_summary() -> None:
    problems = []
    for name, attributes in recipes().items():
        if is_private(name, attributes):
            continue
        docs = [m["text"] for m in map(DOC.match, attributes) if m]
        if not docs:
            problems.append(f"{name}: no [doc(...)] summary")
        elif not docs[0].strip() or not docs[0][0].isupper():
            problems.append(f"{name}: the summary does not start a sentence: {docs[0]!r}")
        elif len(docs[0]) > LONGEST:
            problems.append(f"{name}: the summary is {len(docs[0])} characters, over {LONGEST}")
    assert not problems, "\n".join(problems)
