# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""check_schema_drift.py goes red on drift (F44-065).

The gate dumps each project's tables from its own venv and compares the
dumps. Here the dumps are planted, so what is tested is the comparison the
gate runs in CI: each kind of drift fails it, and what it deliberately
allows (api having more than the worker mirrors) does not.
"""

import copy

import check_schema_drift
import pytest

API = {
    "facts": {
        "id": {"type": "UUID", "nullable": False},
        "subject": {"type": "TEXT", "nullable": False},
        "value": {"type": "JSONB", "nullable": True},
    },
    "users": {"id": {"type": "UUID", "nullable": False}},
}
WORKER = {
    "facts": {
        "id": {"type": "UUID", "nullable": False},
        "subject": {"type": "TEXT", "nullable": False},
    },
}


def _run(monkeypatch: pytest.MonkeyPatch, api: dict, worker: dict) -> int:
    dumps = {"api": api, "worker": worker}
    monkeypatch.setattr(check_schema_drift, "_dump_schema", lambda project, _code: dumps[project])
    return check_schema_drift.main()


def test_matching_schemas_pass(monkeypatch, capsys) -> None:
    assert _run(monkeypatch, API, WORKER) == 0
    assert "No schema drift: 1 worker table(s)" in capsys.readouterr().out


def test_a_nullability_drift_fails(monkeypatch, capsys) -> None:
    worker = copy.deepcopy(WORKER)
    worker["facts"]["subject"]["nullable"] = True
    assert _run(monkeypatch, API, worker) == 1
    expected = "facts.subject: nullable=True in worker, nullable=False in api"
    assert expected in capsys.readouterr().err


def test_a_type_drift_fails(monkeypatch, capsys) -> None:
    worker = copy.deepcopy(WORKER)
    worker["facts"]["subject"]["type"] = "VARCHAR(64)"
    assert _run(monkeypatch, API, worker) == 1
    assert "facts.subject: type=VARCHAR(64) in worker, type=TEXT in api" in capsys.readouterr().err


def test_a_column_api_lacks_fails(monkeypatch, capsys) -> None:
    worker = copy.deepcopy(WORKER)
    worker["facts"]["renamed"] = {"type": "TEXT", "nullable": False}
    assert _run(monkeypatch, API, worker) == 1
    assert "facts.renamed: in worker/app/db.py, missing from api" in capsys.readouterr().err


def test_a_table_api_lacks_fails(monkeypatch, capsys) -> None:
    worker = copy.deepcopy(WORKER)
    worker["dropped"] = {"id": {"type": "UUID", "nullable": False}}
    assert _run(monkeypatch, API, worker) == 1
    assert "dropped: declared in worker/app/db.py, no such table" in capsys.readouterr().err
