# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Every claim in docs/SECURITY.md names a test that exists and runs
(Phase 33 part 3; F44-089, Phase 44 batch 4).

The threat model says what each compromise cannot do. A claim nobody tests
is a hope, so the file names, beside each one, the test that enforces it, as
`path::TestName`. This check fails if:

- a claim row, a list item under a numbered section (`## 1. ...`), names no
  test, whatever its verb: "cannot", "never", "is shown only as";
- any paragraph or list item says "cannot" (or "can't", "can not") and
  names no test;
- a named test's file does not exist, or does not define that test — a Go
  `func TestName(` or a Python `def test_name(` / `async def test_name(`;
- a named test is skipped or marked to fail where it is defined: a Go
  `t.Skip`, `t.Skipf` or `t.SkipNow` in its body; a Python
  `@pytest.mark.skip`, `skipif` or `xfail` on it, `pytest.skip(`,
  `pytest.xfail(` or `pytest.importorskip(` in its body, or a module-level
  `pytestmark` that skips or marks to fail. A skip decided elsewhere (in a
  fixture, a helper or a conftest) is not seen (docs/LIMITS.md).

Paragraphs that say what an attacker *can* do, and the section on what the
model does not cover, are not claims.

Usage: python scripts/check_security_doc.py [path-to-SECURITY.md]
Deterministic, offline, and reads nothing but the document and the files it
names (.claude/rules/determinism.md).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "docs" / "SECURITY.md"

CANNOT = re.compile(r"\b(cannot|can't|can not)\b", re.IGNORECASE)
REFERENCE = re.compile(r"`([\w./-]+\.(?:go|py))::(\w+)`")
NUMBERED_SECTION = re.compile(r"^##\s+\d+\.\s")
LIST_ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")

GO_SKIP = re.compile(r"\bt\.Skip(?:f|Now)?\(")
PY_SKIP_DECORATOR = re.compile(r"^\s*@pytest\.mark\.(?:skip|skipif|xfail)\b")
PY_SKIP_CALL = re.compile(r"\bpytest\.(?:skip|xfail|importorskip)\(")
PY_SKIP_MODULE = re.compile(r"^pytestmark\b.*\b(?:skip|skipif|xfail)\b", re.MULTILINE)


@dataclass(frozen=True)
class Problem:
    line: int
    message: str


@dataclass(frozen=True)
class Block:
    line: int
    text: str
    claim: bool  # a list item under a numbered section


def blocks(text: str) -> list[tuple[int, str]]:
    """Paragraphs and list items, each with the line it starts on."""
    return [(block.line, block.text) for block in read_blocks(text)]


def read_blocks(text: str) -> list[Block]:
    """Paragraphs and list items. A list item runs until the next item, a
    blank line or a heading; fenced code is skipped. A list item under a
    numbered section is a claim row."""
    found: list[Block] = []
    current: list[str] = []
    start = 0
    item = False
    numbered = False
    fenced = False

    def flush() -> None:
        if current:
            found.append(Block(start, " ".join(current), item and numbered))
            current.clear()

    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            fenced = not fenced
            continue
        if fenced:
            continue
        if stripped.startswith("#"):
            flush()
            numbered = bool(NUMBERED_SECTION.match(stripped))
            continue
        if not stripped:
            flush()
            continue
        if LIST_ITEM.match(line):
            flush()
            item = True
        elif not current:
            item = False
        if not current:
            start = number
        current.append(stripped)
    flush()
    return found


def _body(lines: list[str], start: int, go: bool) -> list[str]:
    """The definition's lines, from its signature to the end of its body."""
    if go:
        body = [lines[start]]
        for line in lines[start + 1 :]:
            body.append(line)
            if line.startswith("}"):
                break
        return body
    indent = len(lines[start]) - len(lines[start].lstrip())
    body = [lines[start]]
    for line in lines[start + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    return body


def _definition(path: Path, name: str) -> tuple[list[str], int] | None:
    lines = path.read_text(encoding="utf-8").splitlines()
    if path.suffix == ".go":
        pattern = re.compile(rf"^func {re.escape(name)}\(")
    else:
        pattern = re.compile(rf"^\s*(async )?def {re.escape(name)}\(")
    for index, line in enumerate(lines):
        if pattern.match(line):
            return lines, index
    return None


def defines(path: Path, name: str) -> bool:
    return _definition(path, name) is not None


def skipped(path: Path, name: str) -> bool:
    """Whether the named test is skipped or marked to fail where it is
    defined."""
    found = _definition(path, name)
    if found is None:
        return False
    lines, start = found
    go = path.suffix == ".go"
    body = "\n".join(_body(lines, start, go))
    if go:
        return GO_SKIP.search(body) is not None
    if PY_SKIP_CALL.search(body) or PY_SKIP_MODULE.search("\n".join(lines)):
        return True
    # Its decorators: the lines directly above it, up to a blank line.
    above = start - 1
    while above >= 0 and lines[above].strip():
        if PY_SKIP_DECORATOR.match(lines[above]):
            return True
        above -= 1
    return False


def check(document: Path, root: Path = ROOT) -> list[Problem]:
    problems: list[Problem] = []
    for block in read_blocks(document.read_text(encoding="utf-8")):
        references = REFERENCE.findall(block.text)
        if not references and block.claim:
            problems.append(Problem(block.line, f"claim names no test: {block.text[:100]}…"))
        elif not references and CANNOT.search(block.text):
            problems.append(
                Problem(block.line, f'says "cannot" and names no test: {block.text[:100]}…')
            )
        for relative, name in references:
            path = root / relative
            if not path.is_file():
                problems.append(
                    Problem(block.line, f"names {relative}::{name}, but {relative} does not exist")
                )
            elif not defines(path, name):
                problems.append(
                    Problem(
                        block.line, f"names {relative}::{name}, but {relative} defines no {name}"
                    )
                )
            elif skipped(path, name):
                problems.append(
                    Problem(
                        block.line,
                        f"names {relative}::{name}, which is skipped or marked to fail: "
                        "a test that does not run holds nothing",
                    )
                )
    return problems


def main(argv: list[str]) -> int:
    document = Path(argv[1]) if len(argv) > 1 else DEFAULT
    problems = check(document)
    for problem in problems:
        print(f"{document.name}:{problem.line}: {problem.message}")
    if problems:
        print(f"\n{len(problems)} problem(s).")
        print(f"Every claim in {document.name} must name a test that exists and runs.")
        return 1
    text = document.read_text(encoding="utf-8")
    claims = sum(1 for block in read_blocks(text) if block.claim)
    count = len(REFERENCE.findall(text))
    print(
        f"check_security_doc: {claims} claim row(s), every one and every \"cannot\" names a "
        f"test; {count} reference(s), all found and none skipped."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
