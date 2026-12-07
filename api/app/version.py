# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Which version and commit this control plane runs (F44-069).

The version is the repository's VERSION file: api/Dockerfile copies it to
/app/VERSION, and in a checkout it is two directories above this package.
The commit is CULPRIT_COMMIT, which api/Dockerfile sets from a build
argument of the same name; CI's image build passes the commit it builds.
An image built without it says "unknown" rather than guess.
"""

import os
from pathlib import Path

_HERE = Path(__file__).resolve()


def _version() -> str:
    for candidate in (_HERE.parents[1] / "VERSION", _HERE.parents[2] / "VERSION"):
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8").strip()
    return "dev"


VERSION = _version()


def commit() -> str:
    return os.environ.get("CULPRIT_COMMIT", "").strip() or "unknown"
