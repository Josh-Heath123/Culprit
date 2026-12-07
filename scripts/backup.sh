#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

# Backs up the running deployment's Postgres database via `pg_dump` inside
# the already-running `postgres` container — no separate pg_dump/psql
# client needed on the host, same reasoning as infra/deploy.sh running
# one-off commands through `docker compose run`/`exec` rather than
# assuming host tooling.
#
# By default it reads infra/docker-compose.prod.yml and infra/.env.prod
# beside this script's own directory, wherever it is run from; pass
# --compose-file/--env-file (or set COMPOSE_FILE/ENV_FILE) for any other,
# such as docker-compose.quickstart.yml. The backup goes to backups/ beside
# scripts/, or --out-dir (OUT_DIR).
#
# Always run this before an upgrade (docs/UPGRADING.md) — a migration
# that turns out wrong is far cheaper to recover from with a backup than
# without one.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$SCRIPT_DIR/../infra/docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-$SCRIPT_DIR/../infra/.env.prod}"
OUT_DIR="${OUT_DIR:-$SCRIPT_DIR/../backups}"

while [ $# -gt 0 ]; do
  case "$1" in
    --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --out-dir) OUT_DIR="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 1 ;;
  esac
done

if [ ! -f "$ENV_FILE" ]; then
  echo "$ENV_FILE not found — pass --env-file, or run this next to your infra/.env.prod." >&2
  exit 1
fi

COMPOSE=(docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE")

# POSTGRES_USER/POSTGRES_DB come from .env.prod via the postgres service's
# own env_file (infra/docker-compose.prod.yml) — read the same way here so
# this never needs its own copy of those values.
POSTGRES_USER=$(grep -E '^POSTGRES_USER=' "$ENV_FILE" | cut -d= -f2-)
POSTGRES_DB=$(grep -E '^POSTGRES_DB=' "$ENV_FILE" | cut -d= -f2-)

mkdir -p "$OUT_DIR"
TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT_FILE="$OUT_DIR/culprit-${TIMESTAMP}.sql.gz"

# The roles first, then the database. The dump's owners and grants name
# this project's roles (api-reader, ingestion-writer, ...), which live in
# the cluster rather than the database, so a fresh Postgres has none of
# them; with the roles in the same file, scripts/restore.sh can rebuild
# both in one transaction (F44-017). The roles carry their password hashes:
# this file is as secret as infra/.env.prod.
#
# Written beside its final name and renamed once complete, so a failed or
# interrupted dump never leaves a file that looks like a backup.
echo "==> Dumping the roles and ${POSTGRES_DB} from the running postgres container"
{
  "${COMPOSE[@]}" exec -T postgres pg_dumpall --roles-only -U "$POSTGRES_USER"
  "${COMPOSE[@]}" exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"
} | gzip > "$OUT_FILE.partial"
mv "$OUT_FILE.partial" "$OUT_FILE"

echo "==> Wrote $OUT_FILE ($(du -h "$OUT_FILE" | cut -f1))"

# To restore: scripts/restore.sh, into a fresh Postgres (docs/UPGRADING.md,
# "Restoring a backup"). CI backs up and restores this way on every pull
# request and compares every table's rows (scripts/check_backup_restore.py).
