# Upgrading a running install

For a real-VM install (`docs/INSTALL.md`) or self-managed Docker Compose
deployment. The local quickstart (`just quickstart`) mostly doesn't need
this — tear it down and re-run it instead — **except** that re-running reuses
an existing `infra/.env.prod`, so one generated before a phase that added a
database role is missing that role's password and the bootstrap migration
refuses to run. `docs/LIMITS.md` ("Every service now refuses to start without
its database URL") says what to do.

## The order, and why it's fixed

Always: **pull the new images, run migrations, then restart containers.**
This is exactly what `infra/deploy.sh` does when the `deploy` job is started
by hand (`docs/INSTALL.md` step 6 — it no longer runs on a push), and it's
the same order for a manual upgrade:

```bash
cd ~/culprit
docker compose -f docker-compose.prod.yml --env-file .env.prod pull
docker compose -f docker-compose.prod.yml --env-file .env.prod run --rm api alembic upgrade head
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --remove-orphans
```

Migrating before restarting means the containers are never running code
that expects a schema the database doesn't have yet — restarting first
would have the new API/worker images querying columns that don't exist.
Never restart without migrating first, even if you're fairly sure "this
release didn't touch the schema" — confirm by checking whether
`api/migrations/versions/` gained new files between your current version
and the one you're upgrading to, not by assuming.

## A release that adds a Postgres role needs a new secret first

Every migration that creates a role reads its password from the
environment and **raises rather than defaulting** — so `alembic upgrade
head` fails outright if `infra/.env.prod` does not have it. That is
deliberate (a fail-open default here would provision a least-privilege
role with a committed password), but it means the upgrade order above has
a step before it whenever a release adds one:

`infra/deploy.sh` only copies `docker-compose.prod.yml` and `deploy.sh`
to the VM, so `.env.prod.example` is not there to compare against — fetch
it from the release you are upgrading to:

```bash
cd ~/culprit
curl -fsSL -o /tmp/env.example   https://raw.githubusercontent.com/Josh-Heath123/Culprit/vX.Y.Z/infra/.env.prod.example
diff <(grep -oE '^[A-Z_]+=' .env.prod | sort)      <(grep -oE '^[A-Z_]+=' /tmp/env.example | sort)
```

Add any missing key with a freshly generated value before running
migrations. If you skip it, the migration stops with
`<NAME> must be set in the environment to run this migration` and nothing
has changed — a safe failure, but one that halts the upgrade midway.

**Phase 28 adds two:**

```
FACT_WRITER_DB_PASSWORD=<generate one>
FACT_WRITER_DATABASE_URL=postgresql+asyncpg://fact-writer:<same password>@postgres:5432/culprit
CULPRIT_PROJECT_TOKEN=<generate one, or leave unset>
```

`FACT_WRITER_DB_PASSWORD` is required — the migration will not run
without it. `CULPRIT_PROJECT_TOKEN` is optional and **unset means
`POST /facts/captures` refuses every request**, which is the correct
default for an install that is not uploading captures.

**Phase 30 adds two more:**

```
CAPTURE_WRITER_DB_PASSWORD=<generate one>
CAPTURE_WRITER_DATABASE_URL=postgresql+asyncpg://capture-writer:<same password>@postgres:5432/culprit
```

Both required: the migration creating the `capture-writer` role will not
run without the password, and the api will not start without the URL.
`POST /captures` authenticates with the same `CULPRIT_PROJECT_TOKEN` as
`POST /facts/captures`, so unset still means it refuses every request.

**Phase 31 adds two more:**

```
PROBE_WRITER_DB_PASSWORD=<generate one>
PROBE_WRITER_DATABASE_URL=postgresql+asyncpg://probe-writer:<same password>@postgres:5432/culprit
```

Both required, and the URL is read by **two** processes, not one: the api
(for `POST /readings`) and the worker (whose anomaly job now emits an
impedance reading beside each score). Neither starts without it, and the
migration creating the `probe-writer` role will not run without the
password. `POST /readings` authenticates with the same
`CULPRIT_PROJECT_TOKEN`, so unset still means it refuses every request.

**Phase 32 adds two more:**

```
INVESTIGATION_WRITER_DB_PASSWORD=<generate one>
INVESTIGATION_WRITER_DATABASE_URL=postgresql+asyncpg://investigation-writer:<same password>@postgres:5432/culprit
```

Both required: the migration creating the `investigation-writer` role will
not run without the password, and the api will not start without the URL.
`POST /investigations` authenticates with the same `CULPRIT_PROJECT_TOKEN`.

The same migration makes `incident_candidates` and `incident_anomalies`
read-only, and the worker no longer runs the correlation engine or the
narrative job: an upgraded install keeps its incidents as history, and new
diagnoses arrive as investigations from `culprit diagnose`.

**Phase 32.1** adds no secret, but the `culprit` binary now refuses a
connection `kind` outside the closed set (`http`, `grpc`, `sql`, `message`,
`cache`, `dns`, `auth`) when it loads `culprit.yaml`, as the control plane
already did. A file that says `kind: queue` (or any other kind) for a
connection made `culprit check` and `culprit diagnose` load it and then skip
that edge; it now exits 2 naming the edge. Change `queue` to `message`.

**Phase 33** renames the grant `culprit diagnose` needs to inspect a bearer
token. `probe.auth.token_shape` used to read the token under
`config.read.values`; it now needs `config.inspect.values` for that exact
key, and `config.read.values` no longer counts — storing a value and
inspecting one are different permissions (`docs/PERMISSIONS.md`). An
environment written for the older binary, such as

```yaml
grants:
  config.read.values: [order-service/INVENTORY_TOKEN]
```

still loads, but the audience hypothesis is now refused and the diagnosis
is partial, naming `config.inspect.values`. Rename the grant:

```yaml
grants:
  config.inspect.values: [order-service/INVENTORY_TOKEN]
```

Keep `config.read.values` for that key only if you also want
`culprit env capture` to store the token's value, which you almost
certainly do not.

**Phase 33 part 2 adds six more**, for the three agent roles:

```
AGENT_ADMIN_DB_PASSWORD=<generate one>
AGENT_ADMIN_DATABASE_URL=postgresql+asyncpg://agent-admin:<same password>@postgres:5432/culprit
AGENT_REGISTRAR_DB_PASSWORD=<generate one>
AGENT_REGISTRAR_DATABASE_URL=postgresql+asyncpg://agent-registrar:<same password>@postgres:5432/culprit
AGENT_GATEWAY_DB_PASSWORD=<generate one>
AGENT_GATEWAY_DATABASE_URL=postgresql+asyncpg://agent-gateway:<same password>@postgres:5432/culprit
```

All required: the migration creating the roles will not run without the
passwords, and the api will not start without the URLs.

**`POST /readings` no longer accepts the project token.** It takes an
agent's signed request and nothing else (`docs/PERMISSIONS.md`). A CI job
or script that posted readings with `CULPRIT_PROJECT_TOKEN` now gets `401`;
run those probes through a paired agent instead. The project token keeps
the three capture endpoints and `POST /investigations`, where it is now
recorded as the submitter.

**Phase 33 part 3 adds no secret.** Its migration (`e5b8a2d4c6f1`) gives
`api-reader` SELECT on `agent_nonces`, for the agents screen's "last signed
request", and creates no role. Three changes can still stop something that
worked:

- **An agent refuses a plain-`http` control plane.** A configuration whose
  `control_plane.url` is `http://` to anything but a loopback address no
  longer loads; `culprit agent` stops at start, naming the line. Move the
  control plane behind `https` (the production compose's Caddy does it for
  a real domain). If the path is truly yours and has no certificate, set
  `allow_plain_http: true` under `control_plane:`; the agent then says so at
  every start.
- **The agent image has a `/var/lib/culprit` directory,** owned by its
  non-root user, so a fresh named volume mounted there is writable by the
  agent (`deploy/agent/compose.yaml`). A volume already created from an
  older image keeps the ownership it was made with: if the agent cannot
  write its audit log there, `chown 65532:65532` the volume's contents, or
  start from the recipe.
- **A body sent to an agent route without a valid signature now gets `401`,
  not `422`.** Only a caller that relied on reading validation errors
  without signing sees a difference; a signed request with a bad body still
  gets the `422`.

If you build the frontend image yourself from a modified copy, set the new
build argument `VITE_SOURCE_URL` to where your source is: every page links
to it (AGPL-3.0 section 13; `LICENSING.md`).

**Phase 34 part 1 adds no secret and no migration.** It changes what
`culprit diagnose` does on the machine it runs on:

- **It captures the environment before it walks,** under the grants the
  environment already has, so a later `culprit verify` can tell a fix from a
  change underneath. That is one more read of what `culprit env capture`
  reads, and the same refusals; an environment that grants no capture gets
  none, and the investigation says so.
- **It writes files.** The investigation, the request behind each reading
  and that capture go to a state directory: `$CULPRIT_STATE_DIR`, else
  `$XDG_STATE_HOME/culprit`, `~/.local/state/culprit`, or
  `%LocalAppData%\culprit` on Windows. A CI job or a read-only container
  that runs `culprit diagnose` should set `--state-dir` (or the variable) to
  a writable path; if nothing can be written, diagnose still prints the
  investigation, warns, and the investigation says it cannot be verified.
- **The `verified` criterion's reason has new words** — how to verify this
  investigation, or why it cannot be — and is still never `true` on a
  diagnosis. Anything that matched the old sentence should match on
  `holds`, not the text.

**Phase 35 part 2 adds one role, one migration and one secret; narration is
off unless you turn it on.**

```
NARRATOR_DB_PASSWORD=<generate one>
NARRATOR_DATABASE_URL=postgresql+asyncpg://narrator:<same password>@postgres:5432/culprit
LLM_PROVIDER=none
```

The password and URL are required: migration `a6c2e9d4f8b1` will not
create the role without the password, and the worker will not start without
the URL — even with narration off. `LLM_PROVIDER` may be left out (it means
`none`). To narrate, set `LLM_PROVIDER=ollama` with `NARRATOR_MODEL` and
`OLLAMA_URL`, or `anthropic` with `NARRATOR_MODEL` and `ANTHROPIC_API_KEY`
(`docs/GUIDE.md`'s "Narration, if you want it"); restart the worker and the api.

- **`a6c2e9d4f8b1` adds `narrations`**, append-only like `verifications`.
  A script that runs `TRUNCATE investigations CASCADE` now reaches it too and
  must lift its trigger as the owner (`ALTER TABLE narrations DISABLE
  TRIGGER USER`) and restore it.
- **An `infra/.env.prod` from before this phase lacks the two narrator
  lines.** `just quickstart` reuses an existing file, so add them by hand
  (or move the file aside to have a new one generated) before running it.
- **`culprit_probe` through `culprit mcp` now refuses an address that is not
  a declared endpoint** of the environment (`url`, `base_url`, `host`,
  `port`). An agent that probed something `culprit.yaml` does not declare
  must have it declared under `endpoints:`. `culprit probe` is unchanged.

**Phase 34 part 2 adds one role, two migrations and one secret.**

```
VERIFICATION_WRITER_DB_PASSWORD=<generate one>
VERIFICATION_WRITER_DATABASE_URL=postgresql+asyncpg://verification-writer:<same password>@postgres:5432/culprit
```

Both are required: migration `f2b7d4e9a1c6` will not create the role
without the password, and the api will not start without the URL.

- **`f1a9c3d7e2b4` narrows `api-reader` on `agent_nonces`** to the columns
  `agent_id` and `seen_at`. Anything of yours that read the `nonce` column
  as `api-reader` will be refused; the agents screen reads only those two.
- **`f2b7d4e9a1c6` adds `verifications`**, append-only: no role, the owner
  included, can update, delete or truncate it. A test fixture or a cleanup
  script that ran `TRUNCATE investigations CASCADE` now fails on it, because
  the cascade reaches `verifications`; such a script must lift the trigger
  as the owner (`ALTER TABLE verifications DISABLE TRIGGER USER`) and
  restore it. It also allows `verify` as an agent task kind.
- **An agent keeps a state directory** — `state/` beside its audit log,
  or `--state-dir` — with what verifying its walks needs, including a
  capture. The shipped recipes keep the audit log on a volume, so the state
  directory is on it too. Investigations an agent walked before this
  upgrade have no record there: verifying one answers `inconclusive`.
- **`GET /investigations/{id}/tree` gains `submitted_by`**, and **`TaskResult`
  gains `verification_id` and `verdict`**; nothing was removed.

## A capture from before an upgrade may shape a hex value differently (Q42)

Phase 43's close-out corrected the value-format classifier, in the CLI and
the control plane together: a string of hex digits with no colon, such as
`deadbeef` or a container id, is no longer taken for an IPv6 address
(`ip_address`); it is `opaque`. Nothing in the database changes, and no
migration runs. But a capture records shapes, not values, so a capture
taken by an older binary still says `ip_address` for such a value, and the
newer binary says `opaque` for the same one:

- `culprit verify` across the upgrade — an investigation diagnosed by the
  old binary, verified by the new one — can count that key as changed and
  answer `changed_underneath` for a fix that did not touch it.
- `culprit env diff` between a capture from each side of the upgrade can
  report the same key as a shape difference.

Capture again after upgrading, and diagnose again before verifying a fix
for an investigation walked by the older binary. Captures taken by the
same version always agree.

## A capture from before Phase 44 batch 2 may shape a number differently (F44-011)

Phase 44 batch 2 made the value-format classifier lexical, in the CLI and
the control plane together. Digits alone are now `numeric` whatever the
number: `1` and `0` are no longer `booleanish`, and no bare number from
`1` to `65499` is `port`. Nothing in the database changes, and no
migration runs. But a capture records shapes, not values, so a capture
taken by an older binary still says `port` or `booleanish` for such a
value, and the newer binary says `numeric`:

- `culprit verify` across the upgrade can count that key as changed and
  answer `changed_underneath` for a fix that did not touch it.
- `culprit env diff` between a capture from each side of the upgrade can
  report the same key as a shape difference.

As for Q42: capture again after upgrading, and diagnose again before
verifying a fix for an investigation walked by the older binary.

## A verification can record an observation (F44-055)

Since Phase 44 batch 2, a difference between the captures before and after
a fix on an endpoint's `dns_resolves`, `port_reachable` or
`tls_certificate` is recorded with `"observation": true`, and no longer
makes a verdict `changed_underneath`. Nothing in the database changes and
no migration runs; verifications stored before keep their verdicts and
still validate.

- **Upgrade the control plane before its agents.** An older control plane
  refuses, with a 422, a verification whose difference carries the new
  field. An older agent's verifications are accepted by the newer control
  plane unchanged.
- A fix verified again after the upgrade can answer `verified` where it
  answered `changed_underneath` before, when an observation was the only
  unexplained difference.

## A finding behind an unclassified edge is now `unknown` (F44-063)

Since Phase 44 batch 2, `culprit check` and `culprit diff` give severity
`unknown` to a finding on a component reachable from an entry point only
through a connection whose `criticality` is `unknown` or not given, and
the reason names that connection. Before, such a finding was `degrades`
("declared but not reachable along an on_request_path edge"). Where your
`culprit.yaml` leaves criticality off a connection:

- findings on the components behind it move from `degrades` to
  `unknown`. Since Phase 44 batch 3 (Q48), `--fail-on` counts `unknown` as
  `degrades`, so a CI job on the default `--fail-on=degrades` still fails
  on them, and says why; `--fail-on=breaks_request_path` does not. (Batch
  2's note here said the default no longer failed on them. That was true
  of batch 2 alone, and is corrected below.)
- a suppression or a `severity_overrides` entry still applies first, as
  before.

To rank them, set `criticality: on_request_path` or `background` on the
connection. Nothing stored changes, and no migration runs.

## `unknown` fails the default gate (Q48)

Since Phase 44 batch 3, `culprit check` and `culprit diff` count a finding
of severity `unknown` as `degrades` for `--fail-on`. A finding Culprit
cannot classify must not pass the default gate silently, and must not be
guessed as breaking either:

- `--fail-on=degrades`, the default, fails on it, and the message says how
  many of the findings were `unknown` and why they counted.
- `--fail-on=breaks_request_path` does not fail on it; `--fail-on=any`
  does, as before.
- A report's order and every stored severity are unchanged: an `unknown`
  finding is still listed as `unknown`, below `degrades`.

If a job on the default now fails, set `criticality` on the connections
the reasons name, or suppress the finding with a reason.

## Two Kubernetes captures compare what both read (Q47)

Since Phase 44 batch 3, a Kubernetes capture names, for each key, the
source it was read from: the Deployment's template, or the ConfigMap or
Secret it loads with `envFrom`. Between two Kubernetes captures, a key one
template lists and the other does not is a difference again in
`culprit env diff` and `culprit verify` (it was not, since batch 2), as it
always was in `GET /captures/diff`. And `GET /captures/diff` no longer
lists a key from a ConfigMap or Secret the other capture shows no reading
of. Nothing in the database changes and no migration runs.

- `culprit verify` can answer `changed_underneath` where it answered
  `verified`, when a key was added to or removed from the template.
- A capture taken by an older binary names the template as the source of
  every key, `envFrom` keys included. Compared with a newer capture that
  could not read that ConfigMap or Secret, such a key reads as one the
  template no longer lists. As for Q42: capture again after upgrading,
  and diagnose again before verifying a fix for an investigation walked by
  the older binary.

## Phase 44 batch 3: one migration, one setting, one error shape

- **Migration `d1e5b9c3a7f2`** adds an exclusion constraint to
  `verifications`: one investigation's fault is planted or real, never
  both (F44-041), and creates the `btree_gist` extension, which the
  timescaledb-ha image ships. It changes no row. If an investigation's
  verifications already record both, `alembic upgrade head` stops with the
  count and a query that lists them; nothing is changed, and the choice is
  yours, since `verifications` is append-only. Stay on the previous
  release until it is made.
  The extension is trusted, so the database's owner, or any role with
  CREATE on the database, may create it. If the role you migrate with may
  not (a managed Postgres often gives the application's role less),
  `alembic upgrade head` stops before changing anything and says so
  (Phase 44 batch 4): have a superuser or the database's owner run
  `CREATE EXTENSION btree_gist;` once in that database, then migrate
  again. A server without Postgres's contrib package has no `btree_gist`
  at all, and the migration says that instead.
- **`TRUSTED_PROXY_HOST`** (F44-015): the shipped compose files set it to
  `frontend`, the Caddy service, so the sign-in limit is kept per caller.
  A deployment of your own sets it to its proxy's host name, or leaves it
  unset (one bucket for everyone behind the proxy, as before). Never set it
  to a host that is not the one proxy in front of the api.
- **Error bodies** (F44-044): a 429 from `/api/*` is
  `{"detail": "Rate limit exceeded: ..."}` (was `{"error": ...}`), and an
  agent's broken audit chain answers its 409 with a sentence naming the
  head (was `{"detail": {"message", "seq", "hash"}}`). `culprit agent`
  reads neither body. A client of your own that parsed `error` reads
  `detail`.
- **`AGENT_TASK_DEADLINE_MINUTES`** (F44-014), optional: a claimed agent
  task open longer than this (15 minutes) is failed, never re-queued.

## Exit code 3: it ran, but nothing was checked (Phase 44 batch 5)

Every command now keeps one convention: `0` it ran and the result is
clean, `1` it ran and the result is one a pipeline should stop on, `2` it
could not run, `3` it ran but nothing was checked. Each command's
`--help` ends with what each code means for it. These runs exited `0` and
now exit `3`, with a line on stderr saying why:

- `culprit check` when no fact was extracted, so nothing was compared
  ("No divergences. 0 fact(s) compared");
- `culprit diff` when neither environment's capture holds a fact;
- `culprit env capture` when the capture holds no fact. The capture is
  still written, and lists what was refused;
- `culprit probe` when no reading passed or failed: every one was refused
  or inconclusive;
- `culprit agent verify` on an audit log with no entries.

No other code changed. A CI step that ran one of these and treated
anything but `0` as a failure now fails where it used to pass on nothing,
which is the point. A step that must pass on nothing can accept `3`
explicitly (`culprit check || [ $? -eq 3 ]`); fix what the stderr line
names instead where you can.

## An invariant may not name a pattern (Phase 44 batch 6a, Q53)

A `culprit.yaml` whose `invariants:` entry has a subject ending in `*`
(such as `http:orders-api/*`) is now refused when it is read, and every
command that reads it exits `2` with a message naming the entry. It used to
load and then check nothing: the invariant became a fact about the
pattern's own text, which matched no other fact. Replace it with one
invariant for each subject you mean, or delete it. Suppressions and
severity overrides still take a pattern.

## A short JWT_SECRET_KEY is refused at start-up (Phase 44 batch 6a, F44-086)

The API now refuses to start when `JWT_SECRET_KEY` is shorter than 32
bytes; HS256 needs a key of at least 256 bits. The message gives the
length, never the key. The placeholder in `api/.env.example` and
`infra/.env.prod.example` is refused, so a deployment still running on it
stops at the upgrade, where before it signed sessions with a key anyone
could read. Set a new key before you upgrade:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

A key from `scripts/bootstrap_env.py` is already long enough. Changing the
key signs everyone out once.

## The frontend runs Caddy as a user other than root (Phase 44 batch 6a, F44-088)

The frontend image runs Caddy as the `caddy` user, keeping ports 80 and
443 through a file capability, so no published port moves. A new volume
is created owned by that user. A `caddy-data` or `caddy-config` volume
made by an earlier image belongs to root, and Caddy cannot then write its
certificates. Hand both to the new user once, before starting the new
frontend:

```bash
docker compose -f infra/docker-compose.prod.yml --env-file infra/.env.prod \
  run --rm --no-deps --user 0 --entrypoint chown frontend -R caddy:caddy /data /config
```

The quickstart's volumes (`quickstart-caddy-data`, `quickstart-caddy-config`)
are its own; `just quickstart-down` and a fresh `just quickstart` make
them anew.

## The development stack is reachable from this machine only (Phase 44 batch 6a, F44-085)

`just up` publishes Postgres, Redis, Grafana and Tempo on 127.0.0.1 only.
A tool on another machine that reached them on this one's address no
longer can; reach them through an SSH tunnel instead. The production and
quickstart compose files are unchanged: the frontend's is the only port
either publishes beyond this machine.

## The version and commit need a sign-in (Phase 44 batch 6b, Q55)

`GET /health` (`/api/health` behind Caddy) answers `{"status": "ok"}` and
nothing else. The version and commit it used to name are at `GET /version`
(`/api/version`), for a signed-in user, with the same bearer token the
dashboard uses. A script or monitor that read `version` or `commit` from
`/health` must sign in and read `/version` instead; one that checks only
the status needs nothing. `culprit --version` is unchanged.

## An absolute extract root is refused (Phase 44 batch 6b, F44-131)

A `culprit.yaml` whose `extract.components{}.root` is absolute (`/srv/app`,
`C:/app`) is now refused when it is read: `extract.components.<name>.root:
... is absolute; a root is relative to the directory culprit.yaml is in`.
It never worked as written: the binary joined it to the manifest's
directory, so extraction read a directory that was probably not there.
Write it relative to `culprit.yaml`.

## Deploy copies the backup scripts (Phase 44 batch 6b, Q54)

The deploy job now copies `scripts/backup.sh` and `scripts/restore.sh` to
`~/culprit/scripts/` with the compose files. Copies you made by hand
elsewhere still work; the documented command is the one under "Back up
first".

## Agent tasks stored before Phase 44 may hold a token

Since Phase 44 batch 1 the control plane refuses an agent task that sets a
probe input the catalogue declares secret — today `token`, on
`probe.auth.token_shape` and `probe.auth.propagation` — with a 422 naming
the field and `token_env` instead: the name of a variable in the agent's
own environment (`docs/SECURITY.md` §8). `probe.auth.propagation` takes
`token_env` since Phase 44 batch 2 (version 2); before, it could not be
sent as a task at all.

**Tasks stored before the upgrade keep what they were given.** Nothing
rewrites or deletes them: `agent_tasks` is a record. To find any that hold
a token, as an operator with read access to the database:

```sql
SELECT id, agent_id, created_by, created_at
FROM agent_tasks
WHERE kind = 'probe' AND spec->'inputs' ? 'token';
```

If any come back, treat the token in each as exposed to everyone who could
read `agent_tasks` or `GET /agents/{id}/tasks/{task}`: rotate it at its
issuer. A diagnose task's symptom and an agent's reported reason stored
before the upgrade were not redacted either; the same table holds them
(`spec->'diagnose'->>'symptom'`, `reason`).

## Picking a version

Pin `IMAGE_TAG` in `infra/.env.prod` to a specific release
(`IMAGE_TAG=v0.2.0`), not `latest`. `latest` always points at the most
recent push to `main`, which can be ahead of any tagged release and can
change under you on a routine `docker compose pull` — a third-party
install silently jumping to whatever landed on `main` five minutes ago is
a bad default, even though it's convenient for continuous deployment of
the author's own VM (which is what `docker-compose.prod.yml`'s own
default `IMAGE_TAG=latest` fallback is for). Released versions are tagged
`vX.Y.Z` and published to `ghcr.io/josh-heath123/culprit/{api,worker,frontend}` —
see the repository's Releases/tags for what's available.

## Back up first

Always, before running the migration step above, from the repository's
root:

```bash
scripts/backup.sh
```

It writes `backups/culprit-<timestamp>.sql.gz`: the roles first (they own
the tables and are named in every grant, and a fresh Postgres has none of
them), then the whole database, schema and rows. The roles carry their
password hashes, so keep the file as you keep `infra/.env.prod`. It reads
`infra/docker-compose.prod.yml` and `infra/.env.prod` beside `scripts/`;
`--compose-file`, `--env-file` and `--out-dir` name others. A dump that
fails leaves `<name>.partial`, never a file that looks like a backup.

On a VM the deploy job set up, the files are flat in `~/culprit` and the
scripts in `~/culprit/scripts/` (Q54), so name them: from `~/culprit`, run
`scripts/backup.sh --compose-file docker-compose.prod.yml --env-file
.env.prod`. The block above is the one CI runs as written.

Everything is dumped, which is simpler than choosing and cheap at this
project's scale. If you ever restore, these are what nothing else can give
back:

- **Who can use this install:** `users`, `api_keys`, and the agents with
  what they may do and have done: `agents`, `agent_allowances`,
  `agent_tasks`, `agent_pairing_codes`, `agent_nonces` and the append-only
  `agent_audit_log`.
- **What was found and fixed:** `investigations` with `hypotheses`,
  `fault_edges`, `investigation_readings` and `fault_edge_readings`;
  `verifications` and `narrations`, both append-only.
- **The system model:** `components`, `connections` and `contracts`. It can
  be applied again from your `culprit.yaml` (`just apply-model`), if you
  still have it.
- **History, read-only since Phase 32:** `postmortems`,
  `incident_candidates` and their links, `architecture_decisions`,
  `ai_change_records`, `anomalies` and `invariant_violations`.

The rest comes back by running Culprit again: `captures` and
`configured_facts` from a capture, `intent_facts` and `divergences` from a
check, `readings` from probes (kept 90 days anyway), `raw_events` and
`observed_service_edges` from telemetry as it arrives.

A migration that turns out to be wrong is far cheaper to recover from
with a backup than without one, even though most migrations in this
project are additive and low-risk.

## Restoring a backup

Into a **fresh** Postgres: a new, empty data volume, not migrated, nothing
in it. Stop the stack, move the old volume aside (or point the `postgres`
service at a new one), and start Postgres alone, from the directory that
holds `infra/`:

```bash
docker compose -f infra/docker-compose.prod.yml --env-file infra/.env.prod up -d --wait postgres
```

Then, from the repository's root:

```bash
scripts/restore.sh backups/culprit-<timestamp>.sql.gz
```

It reads `infra/docker-compose.prod.yml` and `infra/.env.prod` as
`scripts/backup.sh` does (`--compose-file`, `--env-file`), and restores in
one transaction that stops at the first error: the roles, then the schema,
the rows and the grants, wrapped in TimescaleDB's own pre- and post-restore
calls. Either everything is restored or nothing is. It refuses a database
that already holds a table, because restoring over one loses data without
failing: until Phase 44 batch 6a this page said to restore into a migrated
database, and doing so left 9 of 34 tables empty, `api_keys` and `readings`
among them, while `psql` exited 0 (F44-017). Then start the rest of the
stack (`infra/deploy.sh`, or `docker compose up -d`) and check that
`docker compose run --rm api alembic current` names the revision you backed
up at.

CI takes a backup and restores it exactly as this page says on every pull
request, and compares every table's rows (`scripts/check_backup_restore.py`).

## Downgrading

Supported one version back, no further. If an upgrade goes wrong:

1. Restore the database backup taken before you upgraded (a migration's
   own `downgrade()` reverses schema changes, but doesn't undo data
   changes a newer version may have written under the new schema — a
   restored backup is the only fully reliable path back).
2. Point `IMAGE_TAG` in `.env.prod` back at the previous version.
3. `docker compose -f docker-compose.prod.yml --env-file .env.prod pull`
   then `up -d --remove-orphans` — no `alembic downgrade` needed if you
   restored the backup, since that already put the schema back too.

Going back more than one version is unsupported: migrations aren't
tested for a multi-version downgrade path, and the older the target
version, the more likely a `downgrade()` from several releases ago
depends on schema state that no longer matches what's actually running.
If you're more than one version behind, upgrade forward one version at a
time instead of trying to skip ahead and back out.
