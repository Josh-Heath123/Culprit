# culprit.yaml reference

`culprit.yaml` describes your system to Culprit: its components and how
they connect, where their source is, how to reach each environment and
what Culprit may look at there, and the rules `culprit check` and
`culprit diagnose` work under. You commit it and review it like code.

Every command that reads it finds it by searching upward from the working
directory, stopping at the filesystem root; `culprit.yml` is accepted too.
Pass `-f <path>` to name a file instead. Every relative path in the file is
resolved against the directory the file is in, not the directory you run
from.

The smallest valid manifest:

```yaml
version: 1
components:
  - name: api
```

How the file is read:

- **Unknown keys are refused, at every level**, naming the key. A
  misspelt key is an error, never a setting silently ignored.
- **Every field has one type.** `max_probes: "5"`, `enabled: 1` or
  `why: 300` is refused. Quote a value that is text but looks like a
  number.
- **Null or empty is refused.** `display_name:` with nothing after it is
  an error. Leave a key out to leave it unset.
- One YAML document only, and no tab characters anywhere: indent with
  spaces.
- **No secrets.** The file names variables and keys, never their values.
  A database is reached through the *name* of a variable holding its
  connection string, and a token through the *name* of a variable holding
  it. A value that looks like a credential is refused, and the error never
  repeats it.

The types below are the schema's: `str` (text), `int` (a whole number),
`bool` (`true` or `false`), `any` (text, a number, a boolean, a list or a
mapping; a date is kept as its text) and `grant` (`true`, `false` or a list
of text). In a field path, `[]` is an item of a list and `{}` is the value
under a key you choose, such as a component or environment name.

The same file can be loaded into the control plane with `just apply-model`.
The control plane stores the components and connections; it accepts and
round-trips the other sections but does not act on them. They are read by
the `culprit` binary.

## version

The schema version. There is one.

```yaml
version: 1
```

| Field | Type | Meaning |
|---|---|---|
| `version` | int | Optional; left out, it is `1`. Any other value, including `0`, is refused as an unsupported version. |

## components

The parts of your system, each with the connections it makes to others.
Connections are written under the component they leave from. Every
connection's `to` must be a component declared in the same file; declare
an external dependency as a bare `- name: x` if need be. Connections give
`culprit check` its graph: a finding on a subject on a request path is
`breaks_request_path`.

```yaml
components:
  - name: orders-api
    kind: service
    display_name: Orders API
    environments: [staging, production]
    labels: {team: payments}
    connections:
      - to: orders-db
        kind: sql
        criticality: on_request_path
      - to: payments-api
        kind: http
        criticality: on_request_path
  - name: orders-db
    kind: database
  - name: payments-api
    kind: external_api
  - name: web
    kind: frontend
    build:
      vite_manifest: frontend/dist/.vite/manifest.json
```

| Field | Type | Meaning |
|---|---|---|
| `components[].name` | str | Required, unique in the file. Lower-case letters, digits, `.`, `_` and `-`, starting with a letter or digit, at most 63 characters. It must match the service's OpenTelemetry `service.name` exactly. |
| `components[].kind` | str | Default `service`. One of `service`, `frontend`, `database`, `queue`, `external_api`, `job`, `cache`, `object_store`. Written as empty text, it is refused. |
| `components[].display_name` | str | Optional. A human-readable name, stored with the component in the control plane. The binary does not act on it. |
| `components[].environments[]` | str | Optional. The environments this component exists in, stored in the control plane. Empty means every environment. The binary does not act on it. |
| `components[].labels{}` | any | Optional. Free-form labels, stored with the component in the control plane. The binary does not act on them. |
| `components[].monitored_metrics[]` | str | Optional. The metrics the control plane's anomaly scoring reads for this component. Empty means every metric seen for it. The binary does not act on it. |
| `components[].connections[].to` | str | Required. The component this one connects to, declared in this file. |
| `components[].connections[].kind` | str | Default `http`. How the connection is made: `http`, `grpc`, `sql`, `message`, `cache`, `dns` or `auth`. A component's one `sql` connection names its schema database (see `database.name` below). Written as empty text, it is refused. |
| `components[].connections[].criticality` | str | Default `unknown`. `on_request_path` (a user request travels over it), `background` or `unknown`. This decides whether a finding is `breaks_request_path`. Written as empty text, it is refused. |
| `components[].build.vite_manifest` | str | Optional. The path to the component's Vite build manifest, relative to `culprit.yaml`; not absolute, and with no `..` segment. The files it names are read for their sizes. A `bundle_gzip_bytes_max` budget needs it. An undeclared build is not checked. |

## extract

What `culprit intent`, `culprit check` and the other commands that read
INTENT run to extract facts from source. An extractor is a command,
written as a list of arguments (no shell is involved), that speaks the
protocol in [EXTRACTOR_PROTOCOL.md](EXTRACTOR_PROTOCOL.md). Every command
listed here runs as you whenever INTENT is read, so review this section as
you would a Makefile; `--no-plugins` runs none of them.

**A component with no entry under `extract.components` is not extracted**,
and the report names it.

```yaml
extract:
  extractors:
    - name: python
      command: ["uv", "run", "culprit-extract-python"]
    - name: node
      command: ["npx", "--no-install", "culprit-extract-node"]
      want: [http_routes, client_calls]
  components:
    orders-api:
      root: api
      extractors: [python]
    web:
      root: frontend
      extractors: [node]
      calls_to: orders-api
```

| Field | Type | Meaning |
|---|---|---|
| `extract.extractors[].name` | str | Required, unique. How `extract.components{}.extractors[]` refers to this extractor. |
| `extract.extractors[].command[]` | str | Required, not empty. The command as a list of arguments, run exactly as written with no shell: no variable in it is expanded (`$HOME` is passed as those five characters). |
| `extract.extractors[].want[]` | str | Optional. Narrows what this extractor is asked for, from `http_routes`, `db_schema`, `config_keys`, `client_calls`, `test_assertions` and `dependencies`. Empty asks for all six. A name outside the six is not refused, and asks for nothing. |
| `extract.components{}.root` | str | Optional. The component's source directory, relative to `culprit.yaml`; extractors run with it as their root. Left out, it is the directory `culprit.yaml` is in. An absolute root (a leading `/` or `\`, or a drive letter) is refused when the file is read, by both the binary and the API. The key above it must be a component declared in this file. |
| `extract.components{}.extractors[]` | str | Optional. Which extractors, by name, run for this component; each must be declared under `extract.extractors`. Empty means every declared extractor. |
| `extract.components{}.artefacts[]` | str | Optional. Files, relative to `culprit.yaml`, that the built-in readers would not find on their own, such as an OpenAPI document in an unusual place. |
| `extract.components{}.calls_to` | str | Optional. The component whose routes this component's HTTP client calls hit; must be declared in this file. An extractor cannot tell whose route `fetch('/api/v2/users')` is, so without this, those calls stay under the caller and are compared against nothing. |

## environments

How to reach each environment, and what Culprit may look at there. Keyed by
environment name: not blank, no spaces or slashes, and not `build`, which
is reserved. Read by `culprit env capture`, `culprit probe`,
`culprit diagnose` and `culprit verify`; `culprit check` ignores it.

`grants` is the permission model. Nothing is looked at unless it is
granted, and what is not granted is recorded as a *refusal*, never left
out silently. [PERMISSIONS.md](PERMISSIONS.md) describes every grant in
full.

```yaml
environments:
  production:
    adapter: compose
    compose:
      project: shop-prod
      files: [deploy/compose.prod.yaml]
    exec:
      pip-freeze: ["docker", "compose", "-p", "shop-prod", "exec", "-T", "orders-api", "pip", "freeze"]
    grants:
      config.read.names: true
      config.read.values: [orders-api/LOG_LEVEL]
      deploy.metadata.read: true
      db.metadata.read: true
      process.exec.allowlist: [pip-freeze]
    components:
      orders-api:
        workload: orders-api
        packages: pip-freeze
        database:
          dsn_env: PROD_ORDERS_DB_URL
        endpoint: {host: orders.internal, port: 443, tls: true}
  local:
    adapter: process
    isolated: true
    components:
      order-service:
        tokens:
          inventory-service: INVENTORY_TOKEN
    endpoints:
      order-service: {host: order-service, port: 8001}
      inventory-service: {host: inventory-service, port: 8002, health_path: /ready}
    grants:
      net.dns.resolve: true
      net.tcp.connect: true
      net.http.outbound: true
      config.read.names: true
      config.inspect.values: [order-service/INVENTORY_TOKEN]
```

| Field | Type | Meaning |
|---|---|---|
| `environments{}.adapter` | str | Required. How the environment is read: `compose` (through `docker compose`), `kubernetes` (through `kubectl`), `process` (the environment `culprit` itself runs in, so exactly one component), or `exec` (a declared command prints each component's environment). |
| `environments{}.compose.project` | str | Optional. The Compose project, as `docker compose -p`. Left out, Compose's own default (the directory name) is used. |
| `environments{}.compose.files[]` | str | Optional. Compose files, as `docker compose -f`, relative to `culprit.yaml`. |
| `environments{}.kubernetes.context` | str | Optional. The kubectl context. Left out, kubectl's current context. |
| `environments{}.kubernetes.namespace` | str | Optional. The namespace. Left out, kubectl's current namespace. |
| `environments{}.exec{}[]` | str | Optional. Named commands, each a non-empty list of arguments run with no shell. Each name must be listed in `grants.process.exec.allowlist`, or the file is refused. No argument may look like a credential; pass credentials through the command's environment. |
| `environments{}.grants{}` | grant | Optional. Keyed by capability name. `true` grants it; absent or `false` withholds it. `config.read.values`, `config.inspect.values`, `db.rows.read` and `process.exec.allowlist` take a non-empty list of named items instead, and refuse `true` and wildcards. An unknown name is refused, and so is any `*.write`: no write capability exists. The names are listed below. |
| `environments{}.components{}.workload` | str | Optional. The Compose service or Kubernetes Deployment. Left out, the component's own name. The key above it must be a component declared in this file; at least one is required. |
| `environments{}.components{}.container` | str | Optional. One container of a multi-container Pod. Left out, the first. |
| `environments{}.components{}.env_command` | str | Names an `exec` command whose output is this component's environment, as NUL-separated `KEY=VALUE` pairs (`env -0`) or a JSON object. Required by the `exec` adapter. |
| `environments{}.components{}.packages` | str | Optional. Names an `exec` command whose output lists installed packages, in `pip freeze` or `npm ls --json` format. |
| `environments{}.components{}.database.dsn_env` | str | Required when `database` is given. The *name* of a variable, in the environment `culprit` runs in, holding the connection string; never the connection string itself. |
| `environments{}.components{}.database.name` | str | Optional. The database part of the `schema:` subjects read here. Where given it must equal the component's schema database: the component it connects to by its one `sql` connection, else `<component>-db`. |
| `environments{}.components{}.endpoint.host` | str | Required when `endpoint` is given. A bare hostname, with no scheme, port or credentials. The network checks (`net.*` grants) are made against it. |
| `environments{}.components{}.endpoint.port` | int | Required when `endpoint` is given. 1 to 65535. |
| `environments{}.components{}.endpoint.tls` | bool | Default `false`. When `true`, the certificate the endpoint presents is inspected too. |
| `environments{}.components{}.endpoint.health_path` | str | Optional. A path such as `/health`, with no query string or credentials, that `culprit diagnose` requests to ask whether a request entering this component succeeds. Point it at something that exercises the request path. |
| `environments{}.components{}.tokens{}` | str | Optional. Keyed by a component this one calls; the value is the *name* of a variable holding the bearer token this component presents to it, never the token. `culprit diagnose` uses it to check the token's audience (it needs `config.inspect.values` for that key). |
| `environments{}.endpoints{}.host` | str | Where `culprit diagnose` reaches a component from where it runs: a bare hostname. The key above it must be a component declared in this file. A component with no entry here uses its own `endpoint`. |
| `environments{}.endpoints{}.port` | int | 1 to 65535. |
| `environments{}.endpoints{}.tls` | bool | Default `false`. As for a component's `endpoint`. |
| `environments{}.endpoints{}.health_path` | str | Optional. As for a component's `endpoint`. |
| `environments{}.isolated` | bool | Default `false`. Declares that nothing but Culprit talks to this environment's databases while a probe measures them. `probe.db.statements_per_request` sends its request only in an environment declared so. |

### Grant names

| Grant | Takes | What it permits |
|---|---|---|
| `config.read.names` | `true`/`false` | The names of a component's environment variables and the shape of each value, never the value. |
| `config.read.values` | list of `<component>/<KEY>` | The literal value of each listed key, kept in the capture; never printed in a report. |
| `config.inspect.values` | list of `<component>/<KEY>` | Reading each listed value in memory so a probe can inspect its structure (a token's audience); nothing stores or emits it. |
| `db.metadata.read` | `true`/`false` | Tables, columns, indexes and the Alembic version, through `dsn_env`. |
| `db.stats.read` | `true`/`false` | The database's own statistics (`pg_stat_statements`, `pg_stat_user_tables`, `pg_stat_user_indexes`). |
| `db.plan.read` | `true`/`false` | Asking the planner how it would run a statement, which executes nothing. |
| `db.rows.read` | list | Nothing reads rows in this release. |
| `deploy.metadata.read` | `true`/`false` | Which image each component runs, through `docker inspect` or the Kubernetes API. |
| `process.exec.allowlist` | list of `exec` names | Running the listed `exec` commands. |
| `net.dns.resolve` | `true`/`false` | Resolving an endpoint's name. |
| `net.tcp.connect` | `true`/`false` | A TCP handshake with an endpoint. |
| `net.tls.inspect` | `true`/`false` | Inspecting an endpoint's certificate (needs `net.tcp.connect` too). |
| `net.http.outbound` | `true`/`false` | `GET` and `OPTIONS` requests to a running service; nothing else. |
| `repo.read`, `telemetry.metrics.read` | `true`/`false` | Used by `probe.dep.version` and `probe.edge.impedance`. |
| `model.read`, `telemetry.logs.read`, `telemetry.traces.read` | `true`/`false` | Accepted; nothing uses them yet. |

## probes

Which probes run, how long each may take, and in which environments.
Nothing else: what a probe may do comes from its own manifest and the
environment's `grants`. Keyed by probe id, `probe.<group>.<name>`. An id
this binary does not know is accepted and reported `inconclusive` when it
runs, so a file stays shareable with a team using a probe plugin. See
[PROBES.md](PROBES.md) for every probe.

```yaml
probes:
  probe.net.tls_validity:
    enabled: false
    reason: certificates are managed by the platform team
  probe.http.route_conformance:
    timeout_ms: 30000
    environments: [staging]
```

| Field | Type | Meaning |
|---|---|---|
| `probes{}.enabled` | bool | Default on. `false` turns the probe off and needs a `reason`. |
| `probes{}.reason` | str | Required when `enabled: false`: why the probe is off. |
| `probes{}.timeout_ms` | int | Optional. Overrides the probe's own timeout, in milliseconds, 0 to 300000. Left out or `0`, the probe's own timeout applies. |
| `probes{}.environments[]` | str | Optional. Restricts the probe to these environments, each declared under `environments`. Empty means every environment. |

## budgets

How fast, or how large, a subject is allowed to be. Each entry becomes an
INTENT fact that the matching probe measures against. Culprit never picks
a threshold for you: a subject with no budget is listed as unbudgeted.
One budget per subject and predicate in a file.

```yaml
budgets:
  - subject: "http:inventory-service/GET /ready"
    predicate: latency_p95_ms
    value: 400
    why: the route the walk asks at inventory-service
  - subject: "http:inventory-service/GET /products"
    predicate: response_items_max
    value: 100
    at: /products
    why: the product list is paged at 100
```

| Field | Type | Meaning |
|---|---|---|
| `budgets[].subject` | str | Required. One subject URI in canonical form; a `*` pattern is refused. `latency_p50_ms` and `latency_p95_ms` name the route `probe.http.latency` measures. `query_mean_ms_max` is on a table (`schema:<database>/<namespace>.<table>`, no column) or on a component of kind `database`. `bundle_gzip_bytes_max` is on `bundle:<component>/<entry>`, for a component with `build.vite_manifest`. `response_items_max` is on a `GET` route (`http:<component>/GET <path>`). |
| `budgets[].predicate` | str | Required. One of `latency_p50_ms`, `latency_p95_ms`, `query_mean_ms_max`, `bundle_gzip_bytes_max`, `response_items_max`. |
| `budgets[].value` | int | Required. Plain decimal digits, unquoted, no leading zero. Milliseconds, 1 to 60000, for the latency and statement predicates; bytes, 1 to 1000000000, for `bundle_gzip_bytes_max`; items, 1 to 1000000, for `response_items_max`. A budget entry may not use a merge key (`<<`). |
| `budgets[].why` | str | Required: why the budget is what it is. |
| `budgets[].at` | str | Only for `response_items_max`: a JSON pointer such as `/products` to the list in the response. Left out, the list is the top level of the response. |

## invariants

Your own assertions about the system. Each becomes an INTENT fact ranked
above anything an extractor reads, and is compared like any other fact: a
route you assert exists, which the code does not serve, is a finding. An
assertion that is wrong produces a finding too.

```yaml
invariants:
  - subject: "http:orders-api/GET /orders/{}/refunds"
    predicate: exists
    why: >-
      The mobile client has shipped against this route since v2.1 and
      cannot be updated remotely.
  - subject: "auth:order-service->inventory-service/audience"
    predicate: audience
    value: inventory-service
    why: inventory-service accepts only tokens minted for it.
```

| Field | Type | Meaning |
|---|---|---|
| `invariants[].subject` | str | Required. One subject URI, in canonical form. A pattern ending in `*` is refused: an invariant is compared by equality, so a pattern would match nothing and check nothing. Write one invariant per subject. |
| `invariants[].predicate` | str | Required. The claim made about the subject, such as `exists`, `required` or `audience`. |
| `invariants[].value` | any | Optional. The value the claim must have. Left out, the invariant asserts that the subject exists. The expected value of a config key may not be written here. |
| `invariants[].why` | str | Required: why this must hold. |

## severity_overrides

Changes the severity of findings on matching subjects, for what the graph
cannot know: a config key that looks cosmetic but takes payments down.

```yaml
severity_overrides:
  - subject: "config:orders-api/LEGACY_PAYMENTS_FLAG"
    severity: breaks_request_path
    reason: >-
      Read by the payments reconciliation cron, which no extractor can see.
      If it is unset, settlement stops.
```

| Field | Type | Meaning |
|---|---|---|
| `severity_overrides[].subject` | str | Required. A canonical subject URI, or a prefix ending in `*` that names at least a subject kind and component, such as `http:orders-api/*`. A bare `*` is refused. |
| `severity_overrides[].severity` | str | Required. One of `breaks_request_path`, `degrades`, `cosmetic`, `unknown`. |
| `severity_overrides[].reason` | str | Required: why the computed severity is wrong here. |

## suppress

Silences findings, with a reason and optionally an end date. A suppressed
finding is marked, not removed: it keeps its severity and carries your
reason in every report.

```yaml
suppress:
  - subject: "http:orders-api/GET /orders/{}/refunds"
    reason: >-
      The refunds endpoint ships next sprint; the dashboard is behind a
      feature flag until then.
    expires: "2027-03-01"
```

| Field | Type | Meaning |
|---|---|---|
| `suppress[].subject` | str | Required. A canonical subject URI, or a prefix ending in `*` that names at least a subject kind and component, such as `http:orders-api/*`. A bare `*` is refused. |
| `suppress[].predicate` | str | Optional. Only findings with this predicate are silenced. Left out, every predicate on the subject. |
| `suppress[].reason` | str | Required: why the finding is acceptable. |
| `suppress[].expires` | str | Optional. A `YYYY-MM-DD` date. The suppression still applies on that day; after it, the finding returns and `culprit check` notes the expired suppression. |

## isolation

Limits on one `culprit diagnose` run. A walk that reaches a limit stops;
what it had not yet tested is reported as unexplored, with the limit as
the reason, and the diagnosis is partial. See [LIMITS.md](LIMITS.md),
"Investigation budgets".

```yaml
isolation:
  max_probes: 40
  max_wall_clock: 2m
  environments:
    production:
      max_probes: 10
```

| Field | Type | Meaning |
|---|---|---|
| `isolation.max_probes` | int | The most probes one investigation runs, counting the reproduction and counterfactual runs. Left out or `0`, 40. May not be negative. |
| `isolation.max_wall_clock` | str | How long the whole walk may take, as a duration such as `2m` or `90s`; must be above zero. Left out, two minutes. |
| `isolation.environments{}.max_probes` | int | A probe limit for one environment, which must be declared under `environments`. Where both this and `isolation.max_probes` are set, the lower applies. May not be negative. |
