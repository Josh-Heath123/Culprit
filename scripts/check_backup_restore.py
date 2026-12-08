#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Fails unless a backup taken as documented restores every row (F44-017).

No test or run had ever restored a backup. This runs the documented commands
as they are written and compares what comes back:

1. The production compose file's own `postgres` service, as two compose
   projects from a scratch directory: the one backed up, and a fresh one with
   an empty volume. Its port is published on 127.0.0.1 here only, so the
   migrations can reach it.
2. The original is migrated to head and given the migration round trip's
   rows (scripts/check_migration_round_trip.py), plus a row in each
   TimescaleDB hypertable and a user.
3. The fenced `bash` block under "## Back up first" in docs/UPGRADING.md runs
   from the repository root, as written.
4. The fenced `bash` block under "## Restoring a backup" that runs
   scripts/restore.sh runs the same way, against the fresh one: up with an
   empty volume, as that section's first block brings it up.
5. Every table's rows are compared, original against restored, and every
   table's grants; the restore must print no error.

The install's own files are the only thing put in: COMPOSE_FILE, ENV_FILE
and OUT_DIR name the scratch ones (scripts/backup.sh and scripts/restore.sh
read all three), and the backup's name replaces `culprit-<timestamp>`.
Nothing else is exported, as nothing else is in the shell of someone
following the page.

Exit codes: 0 every row restored · 1 a table differs or a documented command
failed · 2 the check could not run (no Docker, a missing dependency). Run
locally with `just check-backup-restore`; runs in CI as its own job. Needs
Docker and api's venv.
"""

import asyncio
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from check_migration_round_trip import (  # noqa: E402
    _ALEMBIC_INI,
    _MIGRATION_ROLE_PASSWORDS,
    _in_api_dir,
    _seed_statements,
)

UPGRADING = ROOT / "docs" / "UPGRADING.md"
PROD_COMPOSE = ROOT / "infra" / "docker-compose.prod.yml"
# Found on PATH: on Windows, CreateProcess would find WSL's bash in System32
# before Git Bash.
BASH = shutil.which("bash") or "bash"


def _more_rows() -> tuple[tuple[str, str], ...]:
    """A row in each hypertable, so the restore carries chunks as well as
    tables, and a user. The subject is built, never formatted (§2.3)."""
    from culprit_model.subjects import SubjectKind
    from culprit_model.subjects import build as build_subject

    port = build_subject(SubjectKind.CONFIG, component="rt-alpha", key="PORT")
    return (
        (
            "readings",
            "INSERT INTO readings (taken_at, probe_id, probe_version, target, environment, "
            "verdict, measured, agent_id) "
            f"VALUES (now(), 'probe.config.present', 1, '{port}', 'rt-env', 'pass', "
            "'{}'::jsonb, 'rt-agent')",
        ),
        (
            "raw_events",
            "INSERT INTO raw_events (time, service_name, event_type, message) "
            "VALUES (now(), 'rt-alpha', 'log', 'round trip')",
        ),
        (
            # Not a hypertable: who can sign in, which nothing regenerates.
            "users",
            "INSERT INTO users (username, password_hash, role) "
            "VALUES ('rt-admin', 'not-a-real-hash', 'admin')",
        ),
    )


GRANTS_KEY = "(every table's grants)"

#: Every grant on every table, compared as a table of its own: the roles are
#: in the backup so that these come back.
GRANTS = (
    "SELECT grantee, table_schema, table_name, privilege_type "
    "FROM information_schema.role_table_grants "
    "WHERE table_schema NOT IN ('pg_catalog', 'information_schema') "
    "AND table_schema NOT LIKE '\\_timescaledb%' AND table_schema NOT LIKE 'timescaledb\\_%'"
)

#: Every table outside the system's and TimescaleDB's own schemas.
TABLES = (
    "SELECT quote_ident(table_schema) || '.' || quote_ident(table_name) "
    "FROM information_schema.tables WHERE table_type = 'BASE TABLE' "
    "AND table_schema NOT IN ('pg_catalog', 'information_schema') "
    "AND table_schema NOT LIKE '\\_timescaledb%' AND table_schema NOT LIKE 'timescaledb\\_%' "
    "ORDER BY 1"
)


def _fail(message: str, code: int = 1) -> int:
    print(message, file=sys.stderr)
    return code


def documented(heading: str, runs: str) -> str:
    """The one bash block under a heading of docs/UPGRADING.md that runs a script."""
    text = UPGRADING.read_text(encoding="utf-8")
    section = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## )", text, re.M | re.S)
    if not section:
        raise LookupError(f"docs/UPGRADING.md has no '## {heading}' section")
    blocks = re.findall(r"^```bash\n(.*?)^```", section.group(1), re.M | re.S)
    running = [block for block in blocks if runs in block]
    if len(running) != 1:
        raise LookupError(
            f"'## {heading}' in docs/UPGRADING.md has {len(running)} bash block(s) running {runs}"
        )
    return running[0]


def _env_value(scratch: Path, key: str) -> str:
    for line in (scratch / ".env.prod").read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1]
    raise KeyError(key)


class Stack:
    """The production postgres service, as one compose project."""

    def __init__(self, scratch: Path, project: str) -> None:
        self.scratch = scratch
        self.env = {
            **os.environ,
            "COMPOSE_PROJECT_NAME": project,
            "COMPOSE_FILE": (scratch / "docker-compose.prod.yml").as_posix(),
            "ENV_FILE": (scratch / ".env.prod").as_posix(),
            "OUT_DIR": (scratch / "backups").as_posix(),
        }

    def compose(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                "docker-compose.prod.yml",
                "--env-file",
                ".env.prod",
                *args,
            ],
            cwd=self.scratch,
            env=self.env,
            check=check,
            capture_output=True,
            text=True,
        )

    def up(self) -> None:
        """Postgres, as UPGRADING's restore brings it up."""
        self.compose("up", "-d", "--wait", "postgres")

    def url(self) -> str:
        """The database's address, once the server that stays is up.

        The healthcheck passes while a fresh volume's temporary server runs,
        which then shuts down; the one that stays is PID 1. The fresh stack
        is restored before this is asked, so scripts/restore.sh's own wait is
        what the restore relies on.
        """
        for _ in range(120):
            final = self.compose(
                "exec",
                "-T",
                "postgres",
                "sh",
                "-c",
                'test "$(head -n 1 "$PGDATA/postmaster.pid" 2>/dev/null)" = 1',
                check=False,
            )
            if final.returncode == 0:
                break
            time.sleep(1)
        else:
            raise subprocess.CalledProcessError(1, ["postgres"], stderr="did not finish starting")
        port = self.compose("port", "postgres", "5432").stdout.strip().rsplit(":", 1)[1]
        user, password, database = (
            _env_value(self.scratch, key)
            for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
        )
        return f"postgresql+asyncpg://{user}:{password}@127.0.0.1:{port}/{database}"

    def run(self, command: str) -> subprocess.CompletedProcess:
        """A documented block, from the repository root, as a person runs it."""
        return subprocess.run(
            [BASH, "-c", command], cwd=ROOT, env=self.env, capture_output=True, text=True
        )

    def down(self) -> None:
        self.compose("down", "-v", "--remove-orphans", check=False)


def _scratch_files(scratch: Path) -> None:
    """The prod postgres service alone, its port on 127.0.0.1, and an env file."""
    prod = yaml.safe_load(PROD_COMPOSE.read_text(encoding="utf-8"))
    service = dict(prod["services"]["postgres"])
    service.pop("restart", None)
    service["ports"] = ["127.0.0.1::5432"]
    compose = {"services": {"postgres": service}, "volumes": {"postgres-data": {}}}
    (scratch / "docker-compose.prod.yml").write_text(
        yaml.safe_dump(compose, sort_keys=False), encoding="utf-8"
    )
    (scratch / ".env.prod").write_text(
        f"POSTGRES_USER=culprit\nPOSTGRES_PASSWORD={secrets.token_hex(16)}\nPOSTGRES_DB=culprit\n",
        encoding="utf-8",
    )


async def _execute(url: str, statements) -> tuple[str, Exception] | None:
    import sqlalchemy as sa
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            for label, statement in statements:
                try:
                    await conn.execute(sa.text(statement))
                except Exception as exc:
                    return label, exc
    finally:
        await engine.dispose()
    return None


async def _tables(url: str) -> dict[str, tuple[int, str]]:
    """Every table: its row count, and a digest of its rows in a fixed order."""
    import sqlalchemy as sa
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(url)
    found: dict[str, tuple[int, str]] = {}
    try:
        async with engine.connect() as conn:
            for name in (await conn.execute(sa.text(TABLES))).scalars().all():
                count, digest = (
                    await conn.execute(
                        sa.text(
                            "SELECT count(*), "
                            "coalesce(md5(string_agg(t::text, E'\\n' ORDER BY t::text)), '') "
                            f"FROM {name} t"
                        )
                    )
                ).one()
                found[name] = (count, digest)
            grants = sorted(map(tuple, (await conn.execute(sa.text(GRANTS))).all()))
            found[GRANTS_KEY] = (len(grants), repr(grants))
    finally:
        await engine.dispose()
    return found


def _migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    os.environ["DATABASE_URL"] = url
    os.environ.update(_MIGRATION_ROLE_PASSWORDS)
    with _in_api_dir():
        command.upgrade(Config(_ALEMBIC_INI), "head")


def _errors(stderr: str) -> list[str]:
    return [line for line in stderr.splitlines() if "ERROR" in line or "FATAL" in line]


def main() -> int:
    try:
        import sqlalchemy  # noqa: F401
        from alembic import command
    except ImportError as exc:  # pragma: no cover - environment problem
        return _fail(
            f"cannot run the backup round trip: {exc}\nRun it with `uv run --project api`.", 2
        )
    if (
        not shutil.which("docker")
        or subprocess.run(["docker", "info"], capture_output=True).returncode != 0
    ):
        return _fail("cannot run the backup round trip: Docker is not running.", 2)
    try:
        backup_block = documented("Back up first", "scripts/backup.sh")
        restore_block = documented("Restoring a backup", "scripts/restore.sh")
    except LookupError as exc:
        return _fail(str(exc))

    scratch = Path(tempfile.mkdtemp(prefix="culprit-backup-"))
    _scratch_files(scratch)
    suffix = secrets.token_hex(3)
    original = Stack(scratch, f"culprit-backup-{suffix}")
    fresh = Stack(scratch, f"culprit-restore-{suffix}")
    try:
        print("==> the original: up, migrated to head, given rows")
        original.up()
        url = original.url()
        _migrate(url)
        failure = asyncio.run(_execute(url, (*_seed_statements(), *_more_rows())))
        if failure is not None:
            return _fail(f"could not seed {failure[0]!r} at head: {failure[1]}", 2)
        before = asyncio.run(_tables(url))
        tables = [name for name in before if name != GRANTS_KEY]
        rows = sum(before[name][0] for name in tables)
        print(f"    {len(tables)} table(s), {rows} row(s), {before[GRANTS_KEY][0]} grant(s)")

        print("==> backed up as docs/UPGRADING.md's 'Back up first' says:")
        print(backup_block, end="")
        backup = original.run(backup_block)
        print(backup.stdout, end="")
        if backup.returncode != 0:
            return _fail(f"the documented backup exited {backup.returncode}:\n{backup.stderr}")
        dumps = sorted((scratch / "backups").glob("culprit-*.sql.gz"))
        if len(dumps) != 1:
            return _fail(f"the documented backup wrote {len(dumps)} backup(s), not one: {dumps}")

        print("==> restored into a fresh one as 'Restoring a backup' says:")
        fresh.up()
        command = restore_block.replace("backups/culprit-<timestamp>.sql.gz", dumps[0].as_posix())
        print(command, end="")
        restored = fresh.run(command)
        print(restored.stdout, end="")
        errors = _errors(restored.stderr)
        print(f"    exit {restored.returncode}; {len(errors)} error line(s) on stderr")
        for line in errors[:20]:
            print(f"    {line}")
        if restored.returncode != 0:
            return _fail(
                f"the documented restore exited {restored.returncode}:\n{restored.stderr[-2000:]}"
            )
        after = asyncio.run(_tables(fresh.url()))

        differ = []
        for name in sorted(set(before) | set(after)):
            if before.get(name) != after.get(name):
                was, now = before.get(name, ("no", "")), after.get(name, ("no", ""))
                note = " (the same count, different rows)" if was[0] == now[0] else ""
                differ.append(f"  {name}: {was[0]} row(s) backed up, {now[0]} restored{note}")
        if differ:
            return _fail(
                f"{len(differ)} of {len(tables)} table(s) and the grants did not restore "
                "as backed up:\n" + "\n".join(differ)
            )
        if errors:
            return _fail(f"every row restored, but the restore printed {len(errors)} error line(s)")
        for name, (count, _) in before.items():
            print(f"    {count:4d}  {name}")
        print(f"Backup round trip clean: {len(tables)} table(s), {rows} row(s) and the grants.")
        return 0
    except subprocess.CalledProcessError as exc:
        return _fail(f"{' '.join(exc.cmd)} failed:\n{exc.stderr}", 2)
    finally:
        original.down()
        fresh.down()
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
