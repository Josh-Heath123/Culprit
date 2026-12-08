# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The control plane says which version and commit it runs (F44-069).

It reported no version anywhere, so a bug report against a running install
could not say what it ran. GET /health answers with the version in the
repository's VERSION file and the commit the image was built from
(CULPRIT_COMMIT, a build argument CI sets), without a credential and
without the database, so it answers whenever the process does.
"""

import pathlib

import pytest
from fastapi.testclient import TestClient

VERSION_FILE = pathlib.Path(__file__).resolve().parents[2] / "VERSION"


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    # Not entered as a context manager: the lifespan (database engines, the
    # arq pool) does not start, which is the point.
    return TestClient(app)


def test_health_names_the_version_and_the_commit(client, monkeypatch) -> None:
    monkeypatch.setenv("CULPRIT_COMMIT", "665bd2e3d37ba00065392c804a6f6e263e23b882")
    response = client.get("/health")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "status": "ok",
        "version": VERSION_FILE.read_text(encoding="utf-8").strip(),
        "commit": "665bd2e3d37ba00065392c804a6f6e263e23b882",
    }


def test_a_build_without_a_commit_says_so(client, monkeypatch) -> None:
    monkeypatch.delenv("CULPRIT_COMMIT", raising=False)
    assert client.get("/health").json()["commit"] == "unknown"
