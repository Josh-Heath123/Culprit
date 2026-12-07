# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The Stop hook, .claude/hooks/fast_gates.sh, goes red (F44-065).

The hook is run for real, against a throwaway git repository it is pointed
at with CLAUDE_PROJECT_DIR, with `uv` a stub on PATH that records what it
was asked to run and fails the gate the test names. A failing gate must
block the turn (exit 2, naming the gate and its output); an excluded path
is never linted; and the loop guard lets a session go after two blocks.
"""

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HOOK = ROOT / ".claude" / "hooks" / "fast_gates.sh"

UV_STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
case "$*" in
    *"ruff check"*) gate=ruff; said="bad.py:1:1: E999 planted" ;;
    *check_coupled_files.py*) gate=coupled; said="planted coupling" ;;
    *check_migration_symmetry.py*) gate=symmetry; said="planted asymmetry" ;;
    *) exit 0 ;;
esac
if [ "${STUB_FAIL:-}" = "$gate" ]; then
    echo "$said"
    exit 1
fi
exit 0
"""


def _repo(tmp_path: Path, *files: str) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for name in files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
    return repo


def _hook(bash: str, tmp_path: Path, repo: Path, fail: str = "", session: str = "s1"):
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir(exist_ok=True)
    (stub_dir / "uv").write_bytes(UV_STUB.encode())
    (stub_dir / "uv").chmod(0o755)
    log = tmp_path / "uv.log"
    env = {
        **os.environ,
        "PATH": f"{stub_dir}{os.pathsep}{os.environ['PATH']}",
        "CLAUDE_PROJECT_DIR": str(repo),
        "TMPDIR": str(tmp_path / "tmp"),
        "STUB_LOG": str(log),
        "STUB_FAIL": fail,
    }
    (tmp_path / "tmp").mkdir(exist_ok=True)
    result = subprocess.run([bash, str(HOOK)], input=json.dumps({"session_id": session}), env=env,
                            capture_output=True, text=True, timeout=60, check=False)
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return result, calls


def test_clean_changes_let_the_turn_end(bash, tmp_path) -> None:
    result, calls = _hook(bash, tmp_path, _repo(tmp_path, "api/app/bad.py"))
    assert result.returncode == 0, result.stderr
    assert any("ruff check" in call and "api/app/bad.py" in call for call in calls), calls


def test_a_lint_failure_blocks_the_turn(bash, tmp_path) -> None:
    result, _ = _hook(bash, tmp_path, _repo(tmp_path, "api/app/bad.py"), fail="ruff")
    assert result.returncode == 2
    assert "Fast gates failed" in result.stderr
    assert "ruff:" in result.stderr and "E999 planted" in result.stderr


def test_a_coupling_failure_blocks_the_turn(bash, tmp_path) -> None:
    result, _ = _hook(bash, tmp_path, _repo(tmp_path, "README.md"), fail="coupled")
    assert result.returncode == 2
    assert "coupled-files:" in result.stderr and "planted coupling" in result.stderr


def test_an_asymmetric_migration_blocks_the_turn(bash, tmp_path) -> None:
    repo = _repo(tmp_path, "api/migrations/versions/abc_planted.py")
    result, calls = _hook(bash, tmp_path, repo, fail="symmetry")
    assert result.returncode == 2
    assert "migration-symmetry:" in result.stderr and "planted asymmetry" in result.stderr
    assert any("abc_planted.py" in call and "check_migration_symmetry" in call for call in calls)


def test_the_fixture_corpus_is_never_linted(bash, tmp_path) -> None:
    repo = _repo(tmp_path, "cli/testdata/fixtures/upstream.py", "cli/testdata/demo/sample.py")
    result, calls = _hook(bash, tmp_path, repo, fail="ruff")
    assert result.returncode == 0, result.stderr
    assert not any("ruff check" in call for call in calls), calls


def test_the_loop_guard_lets_the_session_go_after_two_blocks(bash, tmp_path) -> None:
    repo = _repo(tmp_path, "api/app/bad.py")
    codes = [
        _hook(bash, tmp_path, repo, fail="ruff", session="looping")[0].returncode for _ in range(3)
    ]
    assert codes == [2, 2, 0]
