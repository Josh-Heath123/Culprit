# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Run the GUIDE's tour and INSTALL's first diagnosis as written, and hold what they claim.

F44-081, -030, -067, -078 (Phase 44 batch 6b, decision 3). The documented
paths had no end-to-end test; this runs them, as `check_backup_restore.py`
runs UPGRADING's.

- The GUIDE's "Usage: one project, end to end": every bash block, in order, in
  one bash, from the repository's root, as a reader pastes them.
- INSTALL's "Your first diagnosis": its blocks, with the reader's values set
  to the tour's project, and between them the one thing no document can say,
  the reader's own fix (here: the tour's slow server replaced by a fast one).

Every command that fails is recorded by an ERR trap. A `culprit` command may
exit 1 (a finding, a partial diagnosis, a failed probe) or 3 (nothing
checked); 2, or any other command failing, fails this check. Then what the
documents say happens has to have happened (OUTCOMES), and no state
directory may be left inside the project.

Exit 0: both documents ran as written and every claim held. 1: a command
failed, or a claim did not hold. 2: it could not run.

Run with `uv run --project api` (it builds a subject with culprit_model).
Needs the CLI at cli/bin/culprit (`just cli-build`), uv, python3, Docker, and
/tmp/culprit-tour not to exist (the tour makes it; this removes it after).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "GUIDE.md"
INSTALL = ROOT / "docs" / "INSTALL.md"
BASH = shutil.which("bash") or "bash"
TOUR = "/tmp/culprit-tour"

GUIDE_START = "## Usage: one project, end to end"
GUIDE_END = "**On your own repository:**"
INSTALL_SECTION = "## 8. Your first diagnosis"

def install_values() -> dict[str, str]:
    """The reader's own values for INSTALL's first diagnosis, set to the tour's
    project. The route's subject is built, never formatted (§2.3)."""
    from culprit_model.subjects import SubjectKind
    from culprit_model.subjects import build as build_subject

    return {
        "PROJECT": TOUR,
        "ENVIRONMENT": "local",
        "ROUTE": build_subject(SubjectKind.HTTP, component="api", method="GET", path="/health"),
        "BASE_URL": "http://127.0.0.1:8765",
        "SYMPTOM": "web",
        "FROM": "web",
    }

#: Wait until /health answers on 8765, as the GUIDE does.
WAIT = (
    "until python3 -c 'import urllib.request; "
    'urllib.request.urlopen("http://127.0.0.1:8765/health")\' 2>/dev/null; do sleep 0.2; done'
)

#: The reader's broken service, before INSTALL's diagnosis: the tour's slow
#: /health (step 4), which its budget says is too slow.
READERS_FAULT = '\npython3 "$PROJECT/slow.py" & SERVER=$!\n' + WAIT + "\n"

#: The fix a reader makes between INSTALL's diagnosis and its verification:
#: the slow server stopped, /health served without the sleep in its place.
READERS_FIX = (
    "\nkill $SERVER; pkill -f slow.py 2>/dev/null || true\n"
    'python3 -m http.server 8765 --bind 127.0.0.1 --directory "$PROJECT/www"'
    " >/dev/null 2>&1 & SERVER=$!\n" + WAIT + "\n"
)

#: What the documents say happens: (where, the claim, the segment of output it
#: is said of, a pattern that segment must hold).
OUTCOMES = [
    ("GUIDE step 1", "check reports nothing", "GUIDE", r"No divergences"),
    (
        "GUIDE step 2",
        "the diff reports PAYMENTS_API_KEY as breaks_request_path",
        "GUIDE",
        r"(?s)PAYMENTS_API_KEY.{0,300}breaks_request_path|breaks_request_path.{0,300}PAYMENTS_API_KEY",
    ),
    (
        "GUIDE step 3",
        "/orders fails route conformance",
        "GUIDE",
        r"FAILING \(1\)\s*\n\s*probe\.http\.route_conformance\s+http:api/GET /orders",
    ),
    (
        "GUIDE step 4",
        "a complete diagnosis rooted at component:api",
        "GUIDE",
        r"Diagnosis \(COMPLETE\)\s*\n\s*root\s+component:api\b",
    ),
    (
        "GUIDE step 5",
        "a complete diagnosis rooted at the category column",
        "GUIDE",
        r"Diagnosis \(COMPLETE\)\s*\n\s*root\s+schema:db/public\.products\.category",
    ),
    (
        "GUIDE steps 4 and 5",
        "both verifications say verified",
        "GUIDE",
        r"(?s)Verdict \(VERIFIED\).*Verdict \(VERIFIED\)",
    ),
    (
        "INSTALL §8",
        "the diagnosis finds the slow route",
        "INSTALL",
        r"Diagnosis \(COMPLETE\)\s*\n\s*root\s+component:api\b",
    ),
    ("INSTALL §8", "verify says verified", "INSTALL", r"Verdict \(VERIFIED\)"),
]


class CouldNotRun(Exception):
    pass


def section(path: Path, start: str, end: str | None) -> str:
    text = path.read_text(encoding="utf-8")
    if start not in text:
        raise CouldNotRun(f"{path.relative_to(ROOT).as_posix()} has no '{start}'")
    body = text[text.index(start) + len(start) :]
    if end is None:
        following = re.search(r"^## ", body, re.M)
        return body[: following.start()] if following else body
    if end not in body:
        raise CouldNotRun(f"{path.relative_to(ROOT).as_posix()} has no '{end}' after '{start}'")
    return body[: body.index(end)]


def bash_blocks(text: str) -> list[str]:
    return re.findall(r"^```bash\n(.*?)^```", text, re.M | re.S)


def script(guide: list[str], install: list[str], state: str) -> str:
    lines = [
        "set -u -o pipefail",
        # Every failing command, with its status, for the caller to judge.
        "trap 'echo \"@@ERR $? :: $BASH_COMMAND\" >&2' ERR",
        f"export CULPRIT_STATE_DIR={state!r}",
        f"cd {str(ROOT.as_posix())!r}",
    ]
    for number, block in enumerate(guide, start=1):
        lines += [f"echo '@@GUIDE block {number}'", block]
    lines += ["echo '@@GUIDE done'"]
    values = " ".join(f"{key}={value!r}" for key, value in install_values().items())
    lines += [f"export {values}"]
    if install:
        lines += ["echo '@@INSTALL fault'", READERS_FAULT]
        lines += ["echo '@@INSTALL diagnose'", install[0], "echo '@@INSTALL fix'", READERS_FIX]
        for block in install[1:]:
            lines += ["echo '@@INSTALL verify'", block]
        lines += ["echo '@@INSTALL verified'", "kill $SERVER 2>/dev/null || true"]
    # The project must hold no state directory; the reader's must hold the record.
    lines += [
        f"test ! -e {TOUR}/state || echo '@@STATE a state directory is inside the project'",
        'ls "$CULPRIT_STATE_DIR" >/dev/null 2>&1'
        " || echo '@@STATE nothing was kept in the state directory'",
    ]
    return "\n".join(lines) + "\n"


def cleanup() -> None:
    subprocess.run(
        [
            BASH,
            "-c",
            "docker rm -f culprit-tour-db >/dev/null 2>&1;"
            " pkill -f 'slow.py|http.server 8765' 2>/dev/null; true",
        ],
        check=False,
    )
    where = subprocess.run(
        [BASH, "-c", f"cd {TOUR} 2>/dev/null && {{ pwd -W 2>/dev/null || pwd; }}"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if where:
        shutil.rmtree(where, ignore_errors=True)


def failures(stderr: str) -> list[str]:
    # Bash's own errors first: a redirect from a file that is not there (a
    # pasted `<id>`), a command not found, a syntax error. The command never
    # ran, whatever its name.
    found = [
        f"bash: {message}"
        for message in re.findall(r"documented-paths\.sh: line \d+: (.*)$", stderr, re.M)
    ]
    for status, command in re.findall(r"^@@ERR (\d+) :: (.*)$", stderr, re.M):
        if command.lstrip().startswith("culprit ") and status in ("1", "3"):
            continue
        found.append(f"exit {status}: {command}")
    return found


def run(scratch: Path) -> list[str]:
    binary = ROOT / "cli" / "bin" / ("culprit.exe" if os.name == "nt" else "culprit")
    if not binary.is_file():
        raise CouldNotRun(
            f"{binary.relative_to(ROOT).as_posix()} is not built: run `just cli-build`"
        )
    for tool in ("uv", "docker"):
        if shutil.which(tool) is None:
            raise CouldNotRun(f"{tool} is not on PATH")
    exists = subprocess.run([BASH, "-c", f"test -e {TOUR}"], check=False).returncode == 0
    if exists:
        raise CouldNotRun(f"{TOUR} exists: remove it first; the tour makes it")

    guide = bash_blocks(section(GUIDE, GUIDE_START, GUIDE_END))
    if not guide:
        raise CouldNotRun("the GUIDE's tour has no bash block")
    problems: list[str] = []
    try:
        install = bash_blocks(section(INSTALL, INSTALL_SECTION, None))
    except CouldNotRun as missing:
        problems.append(f"INSTALL never reaches a diagnosis: {missing}")
        install = []

    env = {**os.environ, "PATH": os.pathsep.join([str(binary.parent), os.environ.get("PATH", "")])}
    state = (
        subprocess.run(
            [BASH, "-c", f"cd {str(scratch.as_posix())!r} && pwd"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        + "/state"
    )
    # Written as it runs, so a run that hangs still says where.
    log = Path(os.environ.get("KEEP_OUTPUT") or scratch / "documented-paths.log")
    with log.open("w", encoding="utf-8") as sink:
        try:
            # A file, not `bash -c`: the script is longer than Windows lets a
            # command line be.
            path = scratch / "documented-paths.sh"
            path.write_bytes(script(guide, install, state).encode("utf-8"))
            subprocess.run(
                [BASH, path.as_posix()],
                cwd=ROOT,
                env=env,
                stdout=sink,
                stderr=subprocess.STDOUT,
                timeout=1500,
                check=False,
            )
        except subprocess.TimeoutExpired:
            problems.append("the documents did not finish within 25 minutes")
        finally:
            cleanup()
    output = log.read_text(encoding="utf-8", errors="replace")
    print(output[-6000:], file=sys.stderr)

    problems += [f"a command failed: {failure}" for failure in failures(output)]
    problems += [line[len("@@STATE ") :] for line in re.findall(r"^@@STATE .*$", output, re.M)]
    guide_part, _, install_part = output.partition("@@GUIDE done")
    segments = {"GUIDE": guide_part, "INSTALL": install_part}
    for where, claim, segment, pattern in OUTCOMES:
        if not re.search(pattern, segments[segment]):
            problems.append(f"{where}: the document says {claim}, and that did not happen")
    return problems


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="culprit-documented-") as directory:
        try:
            problems = run(Path(directory))
        except CouldNotRun as error:
            print(f"check_documented_paths: could not run: {error}", file=sys.stderr)
            return 2
    if problems:
        print("check_documented_paths: the documents did not hold:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print("check_documented_paths: the GUIDE's tour and INSTALL's first diagnosis ran as written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
