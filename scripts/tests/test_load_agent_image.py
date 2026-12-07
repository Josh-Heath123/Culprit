# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The agent-image guard, and what it prints when it fires (F44-007).

scripts/load_agent_image.sh loads the agent image into kind through an
archive and fails unless the node lists it. CI's e2e job runs it against a
real cluster; here `docker` and `kind` are stubs on PATH. When the guard
fires it must print the four things that would attribute the failure:
kind's version, the node's `ctr -n k8s.io images ls`, the archive's
index.json and the import's own output.
"""

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "scripts" / "load_agent_image.sh"

INDEX = (
    '{"schemaVersion":2,"manifests":'
    '[{"annotations":{"io.containerd.image.name":"culprit-agent:ci"}}]}'
)

DOCKER_STUB = r"""#!/usr/bin/env bash
set -u
case "$1" in
    save)
        out="$4"
        stage="$(mktemp -d)"
        printf '%s\n' "$STUB_INDEX" > "$stage/index.json"
        (cd "$stage" && tar -cf "$out" index.json)
        exit 0 ;;
    exec)
        shift 2
        case "$*" in
            "crictl images")
                echo "IMAGE                                TAG   IMAGE ID        SIZE"
                if [ -f "$STUB_STATE/loaded" ]; then
                    echo "docker.io/library/culprit-agent      ci    09c259fcdc3a7   5.84MB"
                fi
                exit 0 ;;
            "ctr -n k8s.io images ls")
                echo "REF TYPE DIGEST SIZE PLATFORMS LABELS"
                echo "registry.k8s.io/pause:3.10 (the node's ctr listing)"
                exit 0 ;;
        esac ;;
esac
echo "docker stub: unexpected call: $*" >&2
exit 99
"""

KIND_STUB = r"""#!/usr/bin/env bash
set -u
case "$1" in
    version) echo "kind v0.33.0 go1.26 linux/amd64"; exit 0 ;;
    load)
        echo "Image: \"\" with ID \"sha256:09c259fcdc3a7\" not yet present on node, loading..."
        [ "${STUB_KIND_LEAVES:-}" = nothing ] || touch "$STUB_STATE/loaded"
        exit 0 ;;
esac
echo "kind stub: unexpected call: $*" >&2
exit 99
"""


def _posix(path: Path) -> str:
    """A path Git's bash and its tar take as local: /c/... rather than C:/..."""
    text = path.as_posix()
    match = re.match(r"^([A-Za-z]):/(.*)$", text)
    return f"/{match.group(1).lower()}/{match.group(2)}" if match else text


def _run(bash: str, tmp_path: Path, script: Path = SCRIPT, **env_overrides: str):
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for name, body in (("docker", DOCKER_STUB), ("kind", KIND_STUB)):
        (stubs / name).write_bytes(body.encode())
        (stubs / name).chmod(0o755)
    state = tmp_path / "state"
    state.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    env = {
        **os.environ,
        "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}",
        "STUB_STATE": _posix(state),
        "STUB_INDEX": INDEX,
        **env_overrides,
    }
    return subprocess.run(
        [bash, _posix(script), "culprit-ci", "culprit-agent:ci", _posix(work)],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _assert_the_four_are_printed(stdout: str, import_said: str) -> None:
    assert "the agent image is not on the kind node; what would explain it" in stdout
    assert "kind v0.33.0" in stdout, "kind's version"
    assert "(the node's ctr listing)" in stdout, "the node's ctr -n k8s.io images ls"
    assert INDEX in stdout, "the archive's index.json"
    section = stdout.split("--- kind load image-archive's own output", 1)[1]
    assert import_said in section, "the import's own output"


def test_an_image_on_the_node_passes_quietly(bash, tmp_path) -> None:
    result = _run(bash, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "culprit-agent" in result.stdout
    assert "what would explain it" not in result.stdout


def test_an_import_that_leaves_nothing_fires_the_guard_and_prints_the_four(bash, tmp_path) -> None:
    """F44-007: the import returned 0 and the node had no image."""
    result = _run(bash, tmp_path, STUB_KIND_LEAVES="nothing")
    assert result.returncode == 1
    assert "FAIL: the agent image is not on the kind node" in result.stderr
    _assert_the_four_are_printed(result.stdout, "not yet present on node, loading...")


def test_with_the_import_deleted_the_guard_fires_and_prints_the_four(bash, tmp_path) -> None:
    """The brief's mutation, kept as a test: no import at all."""
    source = SCRIPT.read_text(encoding="utf-8")
    import_line = 'kind load image-archive "$archive" --name "$cluster" 2>&1 | tee "$import_log"\n'
    assert source.count(import_line) == 1, "the import line moved; update this test"
    mutated = tmp_path / "load_agent_image_without_import.sh"
    mutated.write_bytes(source.replace(import_line, "").encode())
    result = _run(bash, tmp_path, script=mutated)
    assert result.returncode == 1
    assert "FAIL: the agent image is not on the kind node" in result.stderr
    _assert_the_four_are_printed(result.stdout, "(it printed nothing)")
