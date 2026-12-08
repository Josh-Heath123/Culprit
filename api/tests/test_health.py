# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Which version and commit the control plane runs: to a signed-in user only.

F44-069 made GET /health name the version and the commit the image was
built from (CULPRIT_COMMIT, a build argument CI sets), so a bug report
could say what a running install ran. Q55 (ruled 2026-12-08): a public
commit tells anyone which advisories apply to a running server, and helps
no one who is not signed in. So GET /health answers status only, for anyone
and for the compose health checks, without the database; GET /version
names the version and the commit, to a signed-in user.
"""

import pathlib
import uuid

import pytest
from fastapi.testclient import TestClient

VERSION_FILE = pathlib.Path(__file__).resolve().parents[2] / "VERSION"
COMMIT = "665bd2e3d37ba00065392c804a6f6e263e23b882"


@pytest.fixture
def client():
    from app.main import app

    # Not entered as a context manager: the lifespan (database engines, the
    # arq pool) does not start, which is the point.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def signed_in(client):
    from app.auth.dependencies import require_auth
    from app.auth.security import AuthenticatedUser
    from app.main import app

    app.dependency_overrides[require_auth] = lambda: AuthenticatedUser(
        id=uuid.uuid4(), username="tester", role="member"
    )
    return client


def test_health_answers_status_only_without_a_sign_in(client, monkeypatch) -> None:
    monkeypatch.setenv("CULPRIT_COMMIT", COMMIT)
    response = client.get("/health")
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "ok"}
    assert COMMIT not in response.text


def test_the_version_needs_a_sign_in(client, monkeypatch) -> None:
    monkeypatch.setenv("CULPRIT_COMMIT", COMMIT)
    response = client.get("/version")
    assert response.status_code == 401, response.text
    assert COMMIT not in response.text


def test_the_version_names_the_version_and_the_commit_signed_in(signed_in, monkeypatch) -> None:
    monkeypatch.setenv("CULPRIT_COMMIT", COMMIT)
    response = signed_in.get("/version")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "version": VERSION_FILE.read_text(encoding="utf-8").strip(),
        "commit": COMMIT,
    }


def test_a_build_without_a_commit_says_so(signed_in, monkeypatch) -> None:
    monkeypatch.delenv("CULPRIT_COMMIT", raising=False)
    assert signed_in.get("/version").json()["commit"] == "unknown"
