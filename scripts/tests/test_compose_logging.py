# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Every service in every compose file keeps bounded logs (F44-071).

Docker's default json-file driver keeps a container's whole output for as
long as the container exists, so a control plane left running filled its
disk at whatever rate its services logged. Each service names a driver that
rotates (json-file or local), with a size and a file count.

A compose file found later is covered the day it exists: the files are found
by name, not listed. Two are not run by anything and are left out, with the
reason; an override file's service may take its logging from the file it
overrides.
"""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
SKIP_DIRS = {".git", ".venv", "node_modules", ".pytest_cache"}

#: Compose files no command runs, and why.
NOT_RUN = {
    "cli/testdata/fixtures/fastapi-orders/docker-compose.yml": (
        "an extraction fixture: culprit reads it as input, and tests compare what it reads"
    ),
    "cli/testdata/demo/environments/compose.yml": (
        "a capture fixture for the demo manifest, read as input, never brought up"
    ),
}

#: Override files, and the file each is always layered on.
OVERRIDES = {
    "cli/testdata/agent-recipes/compose.ci.yaml": "deploy/agent/compose.yaml",
    "demo-services/faults/docker-compose.configured.yml": "demo-services/faults/docker-compose.yml",
}


def compose_files() -> list[str]:
    found = []
    for path in ROOT.rglob("*compose*.y*ml"):
        relative = path.relative_to(ROOT)
        if SKIP_DIRS & set(relative.parts):
            continue
        found.append(relative.as_posix())
    return sorted(found)


def _services(relative: str) -> dict:
    document = yaml.safe_load((ROOT / relative).read_text(encoding="utf-8")) or {}
    return document.get("services") or {}


def test_the_files_are_found() -> None:
    files = compose_files()
    assert "infra/docker-compose.prod.yml" in files and "deploy/agent/compose.yaml" in files, files
    for listed in (*NOT_RUN, *OVERRIDES, *OVERRIDES.values()):
        assert listed in files, f"{listed} is named here but no longer exists"


@pytest.mark.parametrize("relative", [f for f in compose_files() if f not in NOT_RUN])
def test_every_service_keeps_bounded_logs(relative: str) -> None:
    base = _services(OVERRIDES[relative]) if relative in OVERRIDES else {}
    unbounded = []
    for name, service in _services(relative).items():
        logging = (service or {}).get("logging") or (base.get(name) or {}).get("logging")
        options = (logging or {}).get("options") or {}
        if (
            not logging
            or logging.get("driver") not in ("json-file", "local")
            or not options.get("max-size")
            or not options.get("max-file")
        ):
            unbounded.append(f"{name}: logging {logging!r}")
    assert not unbounded, f"{relative}: logs grow without bound:\n" + "\n".join(unbounded)
