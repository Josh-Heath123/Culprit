# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""check_agent_image.sh goes red when the image breaks a promise (F44-065).

CI runs the script against the built image. Here `docker` is a stub on
PATH that answers as an image would, with one promise broken at a time:
too large, root, no result, the ungranted task not refused, the granted one
not completed, an audit log that does not verify. Each must fail the
script; the image that keeps every promise must pass it.
"""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "scripts" / "check_agent_image.sh"

# The stub reads its answers from the environment. `run ... agent --once`
# writes the two results into the directory mounted at /var/culprit.
DOCKER_STUB = r"""#!/usr/bin/env bash
set -u
if [ "$1" = image ] && [ "$2" = inspect ]; then
    case "$*" in
        *'{{.Size}}'*) echo "${STUB_SIZE}" ;;
        *'{{.Config.User}}'*) echo "${STUB_USER}" ;;
    esac
    exit 0
fi
if [ "$1" = run ]; then
    var=""
    previous=""
    for arg in "$@"; do
        if [ "$previous" = -v ]; then
            case "$arg" in *:/var/culprit|*:/var/culprit:ro) var="${arg%:/var/culprit*}" ;; esac
        fi
        previous="$arg"
    done
    case "$*" in
        *" agent --once "*)
            outbox="$var/tasks/outbox"
            if [ "${STUB_RESOLVE}" != missing ]; then
                printf '{"id": "resolve", "outcome": "%s"}\n' "${STUB_RESOLVE}" \
                    > "$outbox/resolve.json"
            fi
            printf '{"id": "connect", "outcome": "%s"}\n' "${STUB_CONNECT}" > "$outbox/connect.json"
            exit 0 ;;
        *" agent verify "*)
            exit "${STUB_VERIFY_EXIT}" ;;
    esac
fi
echo "docker stub: unexpected call: $*" >&2
exit 99
"""

GOOD = {
    "STUB_SIZE": "12000000",
    "STUB_USER": "65532:65532",
    "STUB_RESOLVE": "completed",
    "STUB_CONNECT": "refused",
    "STUB_VERIFY_EXIT": "0",
}


def _run(bash: str, tmp_path: Path, **broken: str) -> subprocess.CompletedProcess:
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    (stub_dir / "docker").write_bytes(DOCKER_STUB.encode())
    (stub_dir / "docker").chmod(0o755)
    env = {**os.environ, **GOOD, **broken, "PATH": f"{stub_dir}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run([bash, str(SCRIPT), "local/cli:ci"], env=env, capture_output=True,
                          text=True, timeout=60, check=False)


def test_an_image_that_keeps_every_promise_passes(bash, tmp_path) -> None:
    result = _run(bash, tmp_path)
    assert result.returncode == 0, result.stderr
    assert "OK: local/cli:ci" in result.stdout


@pytest.mark.parametrize(
    ("broken", "says"),
    [
        ({"STUB_SIZE": "30000000"}, "must be under 30000000"),
        ({"STUB_USER": ""}, "runs as 'root'"),
        ({"STUB_USER": "0:0"}, "it must run as a non-root user"),
        ({"STUB_USER": "root"}, "it must run as a non-root user"),
        ({"STUB_RESOLVE": "missing"}, "no result for task resolve"),
        ({"STUB_CONNECT": "completed"}, "the ungranted connect task was not refused"),
        ({"STUB_RESOLVE": "refused"}, "the granted resolve task did not complete"),
        ({"STUB_VERIFY_EXIT": "1"}, ""),
    ],
    ids=["too-large", "no-user", "uid-0", "root", "no-result", "not-refused", "not-completed",
         "audit-does-not-verify"],
)
def test_each_broken_promise_fails(bash, tmp_path, broken: dict, says: str) -> None:
    result = _run(bash, tmp_path, **broken)
    assert result.returncode != 0, f"the script passed an image with {broken}:\n{result.stdout}"
    assert "OK:" not in result.stdout
    assert says in result.stderr
