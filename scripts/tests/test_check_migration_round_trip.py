# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""check_migration_round_trip.py goes red when a migration fails (F44-065).

The round trip itself needs Docker and runs in CI as its own job. What is
tested here is the gate's verdict: alembic and the container are replaced by
fakes, a failure is planted at each step, and the exit code must be 1 for a
migration's failure and 2 for "the gate did not run" (standing invariant
9) — never 0 for either.
"""

import sys
import types

import check_migration_round_trip as round_trip
import pytest


class _Container:
    def __init__(self, *_args, fail_start: bool = False, **_kwargs) -> None:
        self.fail_start = fail_start
        self.stopped = False

    def start(self) -> None:
        if self.fail_start:
            raise RuntimeError("Docker is not running")

    def get_connection_url(self) -> str:
        return "postgresql+asyncpg://test@localhost/test"

    def stop(self) -> None:
        self.stopped = True


def _install(monkeypatch: pytest.MonkeyPatch, *, fail: str = "", seed_failure=None) -> dict:
    """Fakes for alembic and testcontainers; `fail` names the step that raises."""
    calls: dict = {"steps": [], "containers": []}

    def upgrade(_config, revision: str) -> None:
        first = "upgrade" not in calls["steps"]
        calls["steps"].append("upgrade")
        if fail == ("upgrade" if first else "re-upgrade"):
            raise RuntimeError(f"planted failure on {fail}")

    def downgrade(_config, revision: str) -> None:
        calls["steps"].append("downgrade")
        if fail == "downgrade":
            raise RuntimeError("planted failure on downgrade")

    alembic = types.ModuleType("alembic")
    alembic.command = types.SimpleNamespace(upgrade=upgrade, downgrade=downgrade)
    alembic_config = types.ModuleType("alembic.config")
    alembic_config.Config = lambda _ini: object()

    def container(*args, **kwargs):
        made = _Container(*args, fail_start=(fail == "start"), **kwargs)
        calls["containers"].append(made)
        return made

    postgres = types.ModuleType("testcontainers.community.postgres")
    postgres.PostgresContainer = container
    monkeypatch.setitem(sys.modules, "alembic", alembic)
    monkeypatch.setitem(sys.modules, "alembic.config", alembic_config)
    monkeypatch.setitem(sys.modules, "testcontainers", types.ModuleType("testcontainers"))
    community = types.ModuleType("testcontainers.community")
    monkeypatch.setitem(sys.modules, "testcontainers.community", community)
    monkeypatch.setitem(sys.modules, "testcontainers.community.postgres", postgres)

    async def seed(_sa, _url):
        calls["steps"].append("seed")
        return seed_failure

    monkeypatch.setattr(round_trip, "_seed", seed)
    # main() sets DATABASE_URL and the role passwords; keep them out of
    # every other test.
    monkeypatch.setenv("DATABASE_URL", "unset")
    for name in round_trip._MIGRATION_ROLE_PASSWORDS:
        monkeypatch.setenv(name, "unset")
    return calls


def test_a_clean_round_trip_passes(monkeypatch, capsys) -> None:
    calls = _install(monkeypatch)
    assert round_trip.main() == 0
    assert calls["steps"] == ["upgrade", "seed", "downgrade", "upgrade"]
    assert calls["containers"][0].stopped
    assert "Migration round trip clean" in capsys.readouterr().out


def test_a_downgrade_that_fails_with_data_present_fails(monkeypatch, capsys) -> None:
    calls = _install(monkeypatch, fail="downgrade")
    assert round_trip.main() == 1
    assert "downgrade to base failed with data present" in capsys.readouterr().err
    assert calls["containers"][0].stopped


def test_a_re_upgrade_that_fails_is_the_phase_26_1_class(monkeypatch, capsys) -> None:
    calls = _install(monkeypatch, fail="re-upgrade")
    assert round_trip.main() == 1
    assert "re-upgrade after downgrade failed" in capsys.readouterr().err
    assert calls["steps"] == ["upgrade", "seed", "downgrade", "upgrade"]


def test_a_first_upgrade_that_fails_is_not_a_pass(monkeypatch) -> None:
    _install(monkeypatch, fail="upgrade")
    with pytest.raises(RuntimeError, match="planted failure on upgrade"):
        round_trip.main()


def test_no_docker_is_not_run_never_passed(monkeypatch, capsys) -> None:
    _install(monkeypatch, fail="start")
    assert round_trip.main() == 2
    assert "NOT RUN is not the same as passing" in capsys.readouterr().err


def test_a_seed_the_schema_no_longer_has_is_not_run(monkeypatch, capsys) -> None:
    calls = _install(monkeypatch, seed_failure=("components", RuntimeError("no such table")))
    assert round_trip.main() == 2
    assert "could not seed 'components' at head" in capsys.readouterr().err
    assert "downgrade" not in calls["steps"]


def test_the_seed_has_rows_for_the_downgrade_to_rewrite() -> None:
    """The rows are the part that does the work (the module's docstring)."""
    labels = [label for label, _ in round_trip._seed_statements()]
    assert "connections" in labels and len(labels) >= 4, labels
