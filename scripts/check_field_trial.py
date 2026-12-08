# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Run docs/FIELD_TRIAL.md's commands, as written, and fail on any write to the target.

F44-019 (Phase 44 batch 6b, decision 2). The runbook's promise is that a field
trial leaves the project under trial exactly as it found it. This runs its
bash blocks against a vendored third-party project,
cli/testdata/fixtures/third-party/flask-tutorial/, and compares every file and
directory in it, ignored ones included, before and after.

- "## 1. Your values" is the reader's own; this supplies those values instead.
- "## 2. Clone the project, pinned" runs against a scratch git repository made
  from the fixture's files, so the clone and the pin are run for real.
- "## 3." to "## 5." run in one shell, `set -euo pipefail`, with TARGET the
  fixture itself: the runbook's own `git status --ignored` checks after each
  step, and this script's snapshot, both have to hold.

Exit 0: the commands ran and the target is unchanged. 1: something was written
into the target, or a command failed. 2: it could not run (no binary, no bash,
no runbook block where one is expected).

Needs the CLI built at cli/bin/culprit (`just cli-build`) and `uv` on PATH.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = ROOT / "docs" / "FIELD_TRIAL.md"
FIXTURE = ROOT / "cli" / "testdata" / "fixtures" / "third-party" / "flask-tutorial"
BASH = shutil.which("bash") or "bash"

YOUR_VALUES = "1. Your values"
CLONE = "2. Clone the project, pinned"
RUN_IN_ORDER = ("3. Record what runs", "4. Describe the project, from outside it", "5. Run")
OUTPUTS = ("intent.txt", "intent.json", "check.txt", "check.json", "target-commit.txt")


class CouldNotRun(Exception):
    pass


def blocks(text: str) -> dict[str, str]:
    """Each '## ' section's bash, joined, by heading."""
    found: dict[str, str] = {}
    for section in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.M | re.S):
        code = re.findall(r"^```bash\n(.*?)^```", section.group(2), re.M | re.S)
        if code:
            found[section.group(1).strip()] = "".join(code)
    return found


def snapshot(directory: Path) -> dict[str, str]:
    """Every file and directory under it, ignored ones included: path -> content hash."""
    seen: dict[str, str] = {}
    for current, dirs, files in os.walk(directory):
        dirs.sort()
        here = Path(current)
        for name in dirs:
            seen[(here / name).relative_to(directory).as_posix() + "/"] = "dir"
        for name in sorted(files):
            path = here / name
            seen[path.relative_to(directory).as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return seen


def bash(script: str, env: dict[str, str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, "-c", "set -euo pipefail\n" + script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def run(scratch: Path) -> list[str]:
    """The problems found; empty when the trial left the target as it was."""
    binary = ROOT / "cli" / "bin" / ("culprit.exe" if os.name == "nt" else "culprit")
    if not binary.is_file():
        raise CouldNotRun(f"{binary.relative_to(ROOT)} is not built: run `just cli-build`")
    if shutil.which("uv") is None:
        raise CouldNotRun("uv is not on PATH; the runbook's extractor runs through it")

    if not RUNBOOK.is_file():
        raise CouldNotRun("docs/FIELD_TRIAL.md does not exist")
    found = blocks(RUNBOOK.read_text(encoding="utf-8"))
    for heading in (YOUR_VALUES, CLONE, *RUN_IN_ORDER):
        if heading not in found:
            raise CouldNotRun(f"docs/FIELD_TRIAL.md has no bash under '## {heading}'")

    base = {
        **os.environ,
        "CULPRIT_HOME": ROOT.as_posix(),
        "PATH": os.pathsep.join([str(binary.parent), os.environ.get("PATH", "")]),
        "COMPONENT": "flaskr",
    }
    problems: list[str] = []

    # §2, for real: a repository of the fixture's tracked files, cloned and pinned.
    upstream = scratch / "upstream"
    shutil.copytree(FIXTURE, upstream, ignore=shutil.ignore_patterns("instance", "__pycache__"))
    git("init", "-q", cwd=upstream)
    git("add", "-A", cwd=upstream)
    git(
        "-c",
        "user.name=trial",
        "-c",
        "user.email=trial@invalid",
        "commit",
        "-qm",
        "f",
        cwd=upstream,
    )
    pinned = git("rev-parse", "HEAD", cwd=upstream)
    clone = scratch / "clone"
    env = {
        **base,
        "TARGET_URL": upstream.as_posix(),
        "TARGET_COMMIT": pinned,
        "TARGET": clone.as_posix(),
    }
    result = bash(found[CLONE], env, scratch)
    if result.returncode != 0:
        problems.append(f"'## {CLONE}' exited {result.returncode}:\n{result.stderr.strip()}")
    elif git("rev-parse", "HEAD", cwd=clone) != pinned:
        problems.append(f"'## {CLONE}' did not leave the clone at {pinned}")

    # §3 to §5, against the fixture itself.
    trial = scratch / "records"
    env = {**base, "TARGET": FIXTURE.as_posix(), "TRIAL": trial.as_posix()}
    before = snapshot(FIXTURE)
    result = bash("".join(found[h] for h in RUN_IN_ORDER), env, scratch)
    after = snapshot(FIXTURE)

    if result.returncode != 0:
        problems.append(
            f"§3 to §5 exited {result.returncode} (a runbook check or a command failed):\n"
            + (result.stderr.strip() or result.stdout.strip())[-2000:]
        )
    changed = sorted(
        path for path in before.keys() | after.keys() if before.get(path) != after.get(path)
    )
    if changed:
        problems.append("written into the target: " + ", ".join(changed))

    # The project's code is never run: an import that fails before it writes
    # anything leaves no trace in the snapshot, so the rule is held directly.
    manifest = trial / "culprit.yaml"
    if manifest.is_file():
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if "culprit-extract-python" in line and "--no-import" not in line:
                problems.append(f"the trial's culprit.yaml imports the project: {line.strip()}")

    for name in OUTPUTS:
        if not (trial / name).is_file() or (trial / name).stat().st_size == 0:
            problems.append(f"$TRIAL/{name} was not written")
    if (trial / "intent.json").is_file():
        intent = json.loads((trial / "intent.json").read_text(encoding="utf-8"))
        from_source = [
            fact
            for fact in intent.get("facts", [])
            if "python" in json.dumps(fact.get("provenance", ""))
        ]
        if not from_source:
            problems.append(
                "the extractor contributed no fact, so the run proved nothing about it: "
                + (trial / "intent.txt").read_text(encoding="utf-8")[-1500:]
            )
    return problems


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="culprit-field-trial-") as directory:
        try:
            problems = run(Path(directory))
        except CouldNotRun as error:
            print(f"check_field_trial: could not run: {error}", file=sys.stderr)
            return 2
    if problems:
        print("check_field_trial: the runbook did not hold:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print("check_field_trial: the runbook ran as written and left the target unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
