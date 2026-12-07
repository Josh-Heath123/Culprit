# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""`just cli-build` names the binary as the platform runs it (F44-016).

On Windows it wrote cli/bin/culprit, a Windows executable with no .exe,
beside whatever culprit.exe an earlier build had left. PowerShell and an MCP
client launching "culprit" look for culprit.exe, so they ran the stale one,
or none. Go's own GOEXE is ".exe" on Windows and empty everywhere else, so
naming the output with it leaves every other platform's path unchanged.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _recipe(name: str) -> str:
    text = (ROOT / "justfile").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}:[^\n]*\n((?:[ \t]+[^\n]*\n|\n)*)", text, re.M)
    assert match, f"the justfile has no {name} recipe"
    return match.group(1)


def test_cli_build_names_its_output_with_goexe() -> None:
    body = _recipe("cli-build")
    builds = re.findall(r"go build .*?-o (.+?) \./cmd/culprit", body)
    assert builds, f"cli-build does not build ./cmd/culprit:\n{body}"
    for output in builds:
        assert output == "bin/culprit$(go env GOEXE)", (
            f"cli-build writes {output}: on Windows that has no .exe, and PowerShell runs a "
            "stale culprit.exe instead"
        )


def test_the_windows_prerequisite_is_written_down() -> None:
    """The justfile runs bash, so a Windows user needs Git Bash, and is told so."""
    justfile = (ROOT / "justfile").read_text(encoding="utf-8")
    assert re.search(r'^set shell := \["bash"', justfile, re.M), "the justfile no longer runs bash"
    for doc in ("docs/INSTALL.md", "docs/GUIDE.md", "README.md"):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert re.search(r"On Windows,[^.]*\bneeds?\b[^.]*Git Bash", text), (
            f"{doc} does not say Windows needs Git Bash"
        )


def test_the_quickstarts_curl_image_is_pinned_by_digest() -> None:
    """F44-092: the quickstart pulled curlimages/curl:latest, whatever that was that day.

    Pinned by digest, as the review of batch 4 ruled. Dependabot reads no
    image named in a justfile, so the pin is moved by hand (docs/LIMITS.md).
    """
    justfile = (ROOT / "justfile").read_text(encoding="utf-8")
    references = re.findall(r"curlimages/curl\S*", justfile)
    assert references, "the justfile no longer runs curlimages/curl: drop this test"
    for reference in references:
        assert re.fullmatch(r"curlimages/curl:[0-9][\w.-]*@sha256:[0-9a-f]{64}", reference), (
            f"{reference} is not pinned by digest"
        )
