# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The GUIDE names every Docker volume Culprit's stacks leave behind (F44-068).

A volume outlives `docker compose down`, and nothing said what Culprit
leaves on a machine or how to remove it. The GUIDE's "What Culprit leaves on
a machine, and how to remove it" now does; this holds it to every named
volume of the stacks a user brings up, by the name Docker gives it
(`<project>_<volume>`), so a volume added tomorrow is named there too.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs" / "GUIDE.md"
HEADING = "### What Culprit leaves on a machine, and how to remove it"

#: The stacks a user brings up: `just up`, `just quickstart`, a real install.
STACKS = [
    "infra/docker-compose.yml",
    "infra/docker-compose.quickstart.yml",
    "infra/docker-compose.prod.yml",
]


def _section() -> str:
    text = GUIDE.read_text(encoding="utf-8")
    assert HEADING in text, f"docs/GUIDE.md has no '{HEADING}'"
    body = text[text.index(HEADING) + len(HEADING) :]
    end = re.search(r"^##", body, re.M)
    return body[: end.start()] if end else body


@pytest.mark.parametrize("stack", STACKS)
def test_every_volume_is_named_as_docker_names_it(stack: str) -> None:
    compose = yaml.safe_load((ROOT / stack).read_text(encoding="utf-8"))
    project = compose["name"]
    section = _section()
    missing = [
        f"{project}_{volume}"
        for volume in compose.get("volumes") or {}
        if f"`{project}_{volume}`" not in section
    ]
    assert not missing, f"{stack}: the GUIDE does not name {missing}"
