# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""F44-041 (Phase 44 batch 3): "planted or real, never both" becomes a
constraint, in a new migration, d1e5b9c3a7f2.

Two databases, each in its own container, as test_model_migration.py does:
one whose verifications already record an investigation both ways, which
the migration must refuse to change, saying how many and what to do, with
every row left as it was; and one that upgrades, refuses a second label,
and goes down and up again.
"""

import asyncio
import os
from collections.abc import Iterator

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.config import main as alembic_main
from alembic.util import CommandError
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

BEFORE = "a6c2e9d4f8b1"
AFTER = "d1e5b9c3a7f2"


def _insert(investigation: str, verification: str, source: str) -> str:
    return (
        "INSERT INTO verifications (id, investigation_id, environment, verdict, "
        "failing_now_passes, no_regressions, changes_explained, verified_at, source, "
        f"submitted_by, verification, ingested_at) VALUES ('{verification}', '{investigation}', "
        f"'e', 'not_resolved', false, true, true, now(), '{source}', 'project-token', '{{}}', "
        "now())"
    )


def _investigation(name: str) -> str:
    return (
        "INSERT INTO investigations (id, opened_at, environment, symptom) VALUES "
        f"('{name}', now(), 'e', '{{}}')"
    )


async def _run(url: str, *statements: str) -> None:
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            for statement in statements:
                await conn.execute(sa.text(statement))
    finally:
        await engine.dispose()


async def _rows(url: str) -> list[tuple]:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                sa.text("SELECT id, investigation_id, source FROM verifications ORDER BY id")
            )
            return [tuple(row) for row in result]
    finally:
        await engine.dispose()


@pytest.fixture
def container(migration_role_passwords: dict[str, str]) -> Iterator[str]:
    with PostgresContainer("timescale/timescaledb-ha:pg16", driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        os.environ["DATABASE_URL"] = url
        os.environ.update(migration_role_passwords)
        yield url


def test_the_migration_refuses_rows_recorded_both_ways_and_changes_none(
    container: str, alembic_ini: str
) -> None:
    command.upgrade(Config(alembic_ini), BEFORE)
    asyncio.run(
        _run(
            container,
            _investigation("inv-both"),
            _investigation("inv-one"),
            _insert("inv-both", "ver-0000000000000001", "planted"),
            _insert("inv-both", "ver-0000000000000002", "real"),
            _insert("inv-one", "ver-0000000000000003", "real"),
        )
    )
    before = asyncio.run(_rows(container))

    with pytest.raises(RuntimeError) as refused:
        command.upgrade(Config(alembic_ini), AFTER)

    message = str(refused.value)
    assert "1 investigation" in message, message
    assert "planted and real" in message
    assert "GROUP BY investigation_id" in message  # how to list them
    assert asyncio.run(_rows(container)) == before


def test_the_constraint_refuses_a_second_label_and_goes_down_and_up(
    container: str, alembic_ini: str
) -> None:
    command.upgrade(Config(alembic_ini), BEFORE)
    asyncio.run(
        _run(
            container,
            _investigation("inv-a"),
            _insert("inv-a", "ver-0000000000000001", "planted"),
        )
    )
    command.upgrade(Config(alembic_ini), AFTER)

    # The same label again is fine; the other is refused by the database.
    asyncio.run(_run(container, _insert("inv-a", "ver-0000000000000002", "planted")))
    with pytest.raises(DBAPIError, match="ex_verifications_one_source"):
        asyncio.run(_run(container, _insert("inv-a", "ver-0000000000000003", "real")))

    command.downgrade(Config(alembic_ini), BEFORE)
    asyncio.run(_run(container, _insert("inv-a", "ver-0000000000000004", "planted")))
    command.upgrade(Config(alembic_ini), AFTER)
    assert [row[0] for row in asyncio.run(_rows(container))] == [
        "ver-0000000000000001",
        "ver-0000000000000002",
        "ver-0000000000000004",
    ]


# Batch 4, decision 8: under a role that cannot create btree_gist, the
# migration stops before changing anything, naming the extension and what
# to do; and doing it lets the same role upgrade.

_MIGRATOR = (
    "CREATE ROLE migrator LOGIN PASSWORD 'migrator' NOSUPERUSER NOCREATEDB NOCREATEROLE",
    "ALTER TABLE verifications OWNER TO migrator",
    "ALTER TABLE alembic_version OWNER TO migrator",
    # What a migration role needs to add the constraint's index; not CREATE
    # on the database, which is what creating an extension needs.
    "GRANT USAGE, CREATE ON SCHEMA public TO migrator",
)


def _as_migrator(url: str) -> str:
    scheme, rest = url.split("://", 1)
    return f"{scheme}://migrator:migrator@{rest.split('@', 1)[1]}"


async def _scalar(url: str, statement: str):
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            return (await conn.execute(sa.text(statement))).scalar_one()
    finally:
        await engine.dispose()


def test_a_role_that_cannot_create_btree_gist_is_told_what_to_do_and_nothing_changes(
    container: str, alembic_ini: str, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    command.upgrade(Config(alembic_ini), BEFORE)
    asyncio.run(_run(container, *_MIGRATOR))
    may_create = "SELECT has_database_privilege('migrator', current_database(), 'CREATE')"
    assert not asyncio.run(_scalar(container, may_create))
    monkeypatch.setenv("DATABASE_URL", _as_migrator(container))

    with pytest.raises(CommandError) as refused:
        command.upgrade(Config(alembic_ini), AFTER)
    message = str(refused.value)
    assert "btree_gist" in message, message
    assert "CREATE EXTENSION btree_gist;" in message  # what to run
    assert "database test" in message  # where
    assert "superuser or the database's owner" in message  # who can
    assert "Nothing was changed" in message
    assert asyncio.run(_scalar(container, "SELECT version_num FROM alembic_version")) == BEFORE
    assert asyncio.run(
        _scalar(container, "SELECT count(*) FROM pg_extension WHERE extname = 'btree_gist'")
    ) == 0

    # Through alembic's own command line, as `alembic upgrade head` is run:
    # the message, and no traceback.
    capsys.readouterr()
    with pytest.raises(SystemExit):
        alembic_main(argv=["-c", alembic_ini, "upgrade", AFTER])
    printed = capsys.readouterr()
    assert "CREATE EXTENSION btree_gist;" in printed.err + printed.out
    assert "Traceback" not in printed.err + printed.out

    # Doing what it says: an owner of the database creates the extension once.
    asyncio.run(_run(container, "CREATE EXTENSION btree_gist"))
    command.upgrade(Config(alembic_ini), AFTER)
    assert asyncio.run(_scalar(container, "SELECT version_num FROM alembic_version")) == AFTER
