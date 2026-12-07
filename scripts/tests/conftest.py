# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Adds scripts/ (this directory's parent) to sys.path so
test_check_*.py can `import check_coupled_files` / `import
check_migration_symmetry` directly -- both are standalone modules (no
__init__.py, not part of a package), matching how they're actually
invoked in production (`uv run --project api python scripts/check_*.py`),
not vendored or reimplemented for testing.

`bash` is the shell the repository's bash gates run under, for the tests
that run them (F44-065).
"""

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="session")
def bash() -> str:
    """On Windows, Git's bash: a bare "bash" can resolve to System32's WSL
    launcher, which is not the shell these scripts run under."""
    found = shutil.which("bash")
    if found and "system32" not in found.lower():
        return found
    git = shutil.which("git")
    if git:
        for root in (Path(git).parent.parent, Path(git).parent.parent.parent):
            candidate = root / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError("no POSIX bash found to run the shell gates' tests under")
