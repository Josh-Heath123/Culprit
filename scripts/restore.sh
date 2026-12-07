#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

# Restores a backup written by scripts/backup.sh into a fresh, empty
# Postgres (docs/UPGRADING.md, "Restoring a backup"), through the running
# `postgres` container, as backup.sh dumps it: no psql on the host.
#
#   scripts/restore.sh [--compose-file F] [--env-file F] backups/culprit-<timestamp>.sql.gz
#
# Fresh means no table in the target database: not migrated, nothing in
# it. The backup holds the schema as well as the rows, and the roles its
# grants name; restoring over a migrated database used to lose whole tables
# without failing (F44-017, Phase 44 batch 6a). This refuses a database
# that holds any table rather than restore over it.
#
# One transaction, stopping at the first error: a restore either completes
# or leaves the database as it found it. TimescaleDB's own pre- and
# post-restore calls wrap the dump, as its documentation requires for a
# database with hypertables. The `CREATE ROLE` for the database's own
# superuser is left out: the fresh instance already has that role, and
# creating it again is an error. Its `ALTER ROLE` stays.
#
# CI restores a backup this way on every pull request and compares every
# table's rows (scripts/check_backup_restore.py).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$SCRIPT_DIR/../infra/docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/../infra/.env.prod}"
BACKUP=""

while [ $# -gt 0 ]; do
  case "$1" in
    --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
    --env-file) ENV_FILE="$2"; shift 2 ;;
    -*) echo "unknown argument: $1" >&2; exit 1 ;;
    *)
      if [ -n "$BACKUP" ]; then echo "one backup at a time: $BACKUP and $1" >&2; exit 1; fi
      BACKUP="$1"; shift ;;
  esac
done

if [ -z "$BACKUP" ]; then
  echo "usage: scripts/restore.sh [--compose-file F] [--env-file F] backups/culprit-<timestamp>.sql.gz" >&2
  exit 1
fi
if [ ! -f "$BACKUP" ]; then
  echo "$BACKUP not found." >&2
  exit 1
fi
if [ ! -f "$ENV_FILE" ]; then
  echo "$ENV_FILE not found — pass --env-file, or run this next to your infra/.env.prod." >&2
  exit 1
fi

COMPOSE=(docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE")
POSTGRES_USER=$(grep -E '^POSTGRES_USER=' "$ENV_FILE" | cut -d= -f2-)
POSTGRES_DB=$(grep -E '^POSTGRES_DB=' "$ENV_FILE" | cut -d= -f2-)
PSQL=("${COMPOSE[@]}" exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB")

# A fresh volume is initialised by a temporary server that answers on the
# socket and on 127.0.0.1, so the healthcheck passes while it runs, and it
# then shuts down: a restore started then is cut off ("the database system
# is shutting down"). The server that stays is the one the entrypoint
# execs, PID 1, so wait for its postmaster.pid, and for it to answer.
echo "==> Waiting for ${POSTGRES_DB} to finish starting"
for _ in $(seq 1 120); do
  if "${COMPOSE[@]}" exec -T postgres sh -c 'test "$(head -n 1 "$PGDATA/postmaster.pid" 2>/dev/null)" = 1' \
      && "${PSQL[@]}" -tA -c "SELECT 1" > /dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 1
done
if [ -z "${READY:-}" ]; then
  echo "${POSTGRES_DB} did not finish starting in 120 seconds; is the postgres service up?" >&2
  exit 1
fi

TABLES=$("${PSQL[@]}" -tA -c "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema') AND schemaname NOT LIKE '\_timescaledb%' AND schemaname NOT LIKE 'timescaledb\_%'")
if [ "$TABLES" != "0" ]; then
  echo "${POSTGRES_DB} already holds ${TABLES} table(s). Restore into a fresh Postgres: a new, empty" >&2
  echo "volume, not migrated (docs/UPGRADING.md, \"Restoring a backup\"). Nothing was changed." >&2
  exit 1
fi

echo "==> Restoring $BACKUP into ${POSTGRES_DB}, in one transaction"
{
  echo "CREATE EXTENSION IF NOT EXISTS timescaledb;"
  echo "SELECT public.timescaledb_pre_restore();"
  gunzip -c "$BACKUP" | grep -v -x -F -e "CREATE ROLE ${POSTGRES_USER};" -e "CREATE ROLE \"${POSTGRES_USER}\";"
  echo "SELECT public.timescaledb_post_restore();"
} | "${PSQL[@]}" --single-transaction > /dev/null

echo "==> Restored. Start the rest of the stack, then check: docker compose run --rm api alembic current"
