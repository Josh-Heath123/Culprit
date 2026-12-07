# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""docs/MANIFEST.md is the culprit.yaml reference (Phase 44 batch 5,
decision 7: F44-074).

Every field of the manifest schema both readers share (Q28:
shared/tests/manifest_schema.json, which the API's model and the Go loader
are each tested equal to) is named in the reference by its path, in
backticks, as the schema writes it. A field added to the schema and not to
the reference fails here.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "shared" / "tests" / "manifest_schema.json"
REFERENCE = ROOT / "docs" / "MANIFEST.md"


def fields() -> dict[str, str]:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))["fields"]


def unmentioned(reference: str) -> list[str]:
    return [path for path in sorted(fields()) if f"`{path}`" not in reference]


def test_the_schema_is_read() -> None:
    assert len(fields()) > 50 and "version" in fields()


def test_the_reference_names_every_field_of_the_schema() -> None:
    assert REFERENCE.exists(), "docs/MANIFEST.md, the culprit.yaml reference, does not exist"
    missing = unmentioned(REFERENCE.read_text(encoding="utf-8"))
    assert not missing, f"docs/MANIFEST.md does not mention {missing}"


def test_a_field_left_out_is_named() -> None:
    every = "\n".join(f"`{path}`" for path in fields())
    assert unmentioned(every) == []
    assert unmentioned(every.replace("`isolation.max_probes`", "")) == ["isolation.max_probes"]
