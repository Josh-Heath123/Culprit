# Culprit — field-readiness plan (Phase 44)

Written 2026-11-21 by the architecture session, at the owner's request. It is
the plan of record after `docs/DELIVERY_PLAN.md`, and the master brief for an
exhaustive audit and optimisation of the whole application before the first
field trial. Read it whole at the start of every run of Phase 44, after
`docs/HANDOFF.md`.

---

## §1. Why this phase, and what "ready" means

Culprit is a deterministic diagnostic and fault-isolation engine: "a
multimeter for software".
- **What it does:** it compares three planes — INTENT, CONFIGURED and
  OBSERVED — and reports where two of them disagree. It then walks the system
  model to isolate the root fault, runs read-only probes, and closes the loop
  with `culprit verify`, whose verdicts are `verified`, `not_resolved`,
  `changed_underneath` and `inconclusive`.
- **What it promises:** the machine establishes facts and an LLM only
  narrates them, so Culprit stays useful with the AI layer removed.
- **Who it is for:** solo developers and small teams without SRE staff. They
  use it directly, or through an AI coding agent over MCP, in development and
  CI, and in production under least privilege.

The next step is a field trial: the owner runs Culprit against an open-source
project he neither wrote nor controls. That is also Phase 29's condition for
publishing. This phase makes the application ready for that trial, and proves
it.

**Ready for the field trial means all of these, and nothing less:**

1. **Installable by a newcomer.** Someone new can install Culprit from source
   and get a correct first result on an unfamiliar repository by following
   `docs/INSTALL.md` and `docs/GUIDE.md` alone, on Linux and on Windows.
2. **Never states a wrong fact.** On a project Culprit has never seen, it
   never presents a wrong fact as a fact. What it cannot see, it says it
   cannot see.
3. **Never writes or leaks.** It never writes to, changes, or leaks from the
   system it diagnoses. Every secret it reads stays redacted on every way out.
4. **Repeatable.** The same inputs give the same record and the same verdict.
5. **Fails cleanly.** Every failure a field trial can plausibly hit ends in a
   clear, actionable message and a consistent state, never a stack trace or a
   silent wrong answer.
6. **Clear interfaces.** The CLI output, the dashboard and the MCP responses
   are clear, consistent with the identity, and usable at desktop, tablet and
   phone widths.
7. **Proven.** Every claim above is backed by something that ran.

A successful build, or green CI, is not readiness.

---

## §2. Rules for every run of this phase

These rules add to `docs/HANDOFF.md`'s header, the standing invariants
(`docs/DIAGNOSTIC_PLAN.md` §3), D1–D8 and P1–P8, all of which still bind.
Where this section and the handoff differ, the handoff wins: raise the
difference (handoff §6).

### Inspect before you change

- **Read the code behind every claim.** A docstring, a doc or a plan is not
  the code.
- **Reproduce before you call it a bug.** Before you call something dead,
  `git grep` every caller, route, workflow and test that names it.
- **Map the repository as it is,** not as the docs describe it. Where the two
  differ, the difference is itself a finding.

### Preserve what Culprit is

- **Remove nothing.** No feature, command, route, probe, screen or API
  endpoint is removed. Where something looks obsolete (see §4.1, legacy
  surfaces), record it as a finding with the evidence: removing it is the
  owner's decision.
- **Keep what Culprit claims.** Do not change:
  - a verdict rule;
  - the determinism boundary;
  - what counts as evidence;
  - the three planes;
  - any D-rule.
- **Never loosen a gate.** That means:
  - no `continue-on-error`;
  - no skipped or `xfail` test;
  - no weakened assertion;
  - no widened budget;
  - no retry that hides a flake.

  A flaky check is a defect, and it gets its cause found (D6).
- **Never widen privilege.** Add no `mutate`-effect probe, no `*.write`
  capability and no database grant.
- **Never edit an applied migration.** A schema change gets a new migration,
  round-trip tested.
  The one exception (Q50, 2026-12-07): a check added before a migration's
  first change, which only stops it with a clearer message, leaving every
  path on which it succeeded unchanged.
- **Ask before adding anything.** Raise any new dependency, service or tool
  first (§6), and prefer the standard library and what is already in the
  lockfiles.
- **Change code only for a recorded finding,** and only as much as the
  finding needs. Do not rewrite working code for style.

### Prove every change

- **Show the test fail first.** A fix lands with a test that failed before it
  (shown red in the report) and passes after it. A new or changed gate lands
  with a mutation that turns it red.
- **Two readers of one value read one value.** A rule implemented in both Go
  and Python is held by a shared fixture under `shared/tests/`, not by two
  lists.
- **Keep the docs true.** Every behaviour change updates `docs/LIMITS.md`
  (invariant 7). Where users must act, it also updates `docs/UPGRADING.md`.
  Docs and code change in the same commit.
- **Never claim what did not run.** Never write "works", "fixed" or "verified"
  for something that did not run. Every finding and every result carries one
  of three labels:
  - **VERIFIED:** reproduced or tested here, with the command and its output;
  - **RISK:** reasoned from the code, not reproduced;
  - **UNTESTED:** could not be run here, with the reason (needs Linux, Docker,
    Kubernetes, credentials, a third-party system, or the owner).

### Work within the machine

- **The laptop runs out of memory.**
  - Run gates one at a time, in the foreground.
  - Never run the fault library, or the demo stack with its faults, locally:
    they run in CI.
  - Run the quickstart stack only on its own, and bring it down afterwards.
  - Leave no background watcher running. When a CI run is long, record its
    id and poll it in the foreground, or stop and let the review read it.
- **Linux CI is the reference.** Windows is the second platform the owner
  uses, and a difference between the two is a finding.
- **A fresh clone is a different machine.** Before calling anything done,
  verify it again from a clean clone.

### Stop instead of deciding

- **Raise these in handoff §3 and §6, and decide none of them yourself:**
  - anything architectural;
  - anything that changes what Culprit claims;
  - any visual change beyond the identity in `docs/DELIVERY_PLAN.md` §2;
  - any fix that needs the owner's credentials, accounts or money, or a
    third-party system;
  - any destructive operation.
- **Never do any of these:**
  - delete data;
  - drop a table;
  - reset a database other than a disposable test container;
  - deploy, publish, release, or cut a tag.
- **One part per run.** Each run does one part of this phase and stops (the
  `/next` rule). The pull request stays a draft until the run report is
  committed. The owner merges after the architecture review.

---

## §3. How the phase runs

- **Part 1, the audit (§4).**
  - Read, run and record, with no product change.
  - It writes the findings register (§5) and proposes batches, then stops for
    review.
  - The review rules on every finding: fix it (and in which batch), defer it
    with a LIMITS entry, reject it with a reason, or put it to the owner.
- **Parts 2 to n, the batches.**
  - Each batch is its own branch and pull request, briefed in §6 by the
    review before it.
  - They run in the order the review sets, normally:
    1. S1 correctness and security;
    2. reliability and edge cases;
    3. the backend and performance;
    4. the interface, with before-and-after screenshots for the owner to
       approve;
    5. documentation and the first-run experience.
  - A batch stays small enough to review: one area, or about ten findings.
- **The last part, readiness (§7).** The regression pass, the fresh-clone
  walkthroughs, the readiness assessment and the field-trial runbook.

---

## §4. Part 1 — the audit (brief, 2026-11-21)

**Setup.**
- Work on branch `phase-44-audit`, cut from `origin/main`. Its first commit is
  the review (handoff §1 names the patch).
- **Change no product code, test or workflow in this part.** Commit only this
  plan's §5 and the handoff report.
- Keep scratch scripts, screenshots, logs and probe output outside the
  repository, in `../audit-44/` (the folder above it), where the architecture
  session can read them.

**Step 0.**
- **Attribute `main`'s red push run first.** Run 44881325932 on `ddb275e`
  failed `e2e (stub)` at the step "The agent's Kubernetes and systemd
  recipes", so `narration-parity` was skipped and `gate` failed. The same tree
  passed on PR #70's run 44880245200.
  1. Read the failed log: `gh run view 44881325932 --log-failed`.
  2. Attribute the cause.
  3. Rerun the failed jobs: `gh run rerun 44881325932 --failed`.
  4. Record both, by id.

  A flaky required check is a defect (D6), so it becomes a finding with its
  cause. If the cause is in the code, stop and raise it.
- Run the gate set once (`/verify`), one gate at a time, as the baseline.

**How to work through 4.1 to 4.9.**
- Subagents may read in parallel; nothing that runs code runs in parallel.
- For each area, record what you inspected and what you ran, not only what
  you found. The review needs to see the coverage.

### 4.1 Map the application as it is

- **Inventory every surface a user or an agent touches:**
  - each `culprit` subcommand (`intent`, `env` with `env capture`, `diff`,
    `check`, `diagnose`, `probe`, `verify`, `agent` with `agent init` and
    `agent pair`, `mcp`; corrected for F44-037), with its
    flags and exit codes;
  - each API package under `api/app/` and its authorisation;
  - each worker consumer;
  - each MCP tool, in `mcp_server/` and in `culprit mcp`;
  - each dashboard route in `frontend/src/routes/`;
  - each extractor;
  - each `just` recipe a user is told to run;
  - each workflow job.
- **For each surface, record:** what it is for, which docs describe it,
  which tests exercise it, and whether it can be reached from the documented
  journey.
- **Legacy surfaces.** Culprit began as an incident-correlation copilot
  (Phases 0–24), and Phase 32 removed the correlation engine and the
  narrative job. Code from that era remains:
  - incidents;
  - postmortems (the `PostmortemList` and `PostmortemEditor` routes);
  - RAG memory (`worker/app/rag`, `api/app/memory`);
  - anomaly detection (`worker/app/anomaly`);
  - the ingest gateway and Redis Streams.

  For each one, establish by evidence whether it is reachable, written to,
  read from, tested, documented, and coherent with the diagnostic product.
  Record one finding per surface. **Remove nothing.**

### 4.2 The core: does it work, together, and repeatably?

- **The journeys, end to end, through the real binary.** Use the demo, in CI
  wherever the stack is needed. Record each step's output.
  - The CLI loop on a repository: `intent`, then `env capture`,
    `diff`, `check`, `diagnose` and `probe`, then `verify` twice. A wrong fix
    must give `not_resolved`; the right fix must give `verified`.
  - The same loop through `culprit agent` and the control plane, seen in the
    dashboard.
  - The same loop through MCP, as an AI coding agent would drive it.
- **Determinism.** Q42 found a record that changed with Docker's random
  hostname; hunt for the rest.
  - Run each command twice on identical input and diff the canonicalised
    outputs.
  - Read for: Go map iteration, unsorted filesystem walks, `time.Now`, random
    ids, float formatting, locale and time zone, Python set order, the order
    concurrent work finishes in, and any runtime-supplied value captured as
    configuration.
  - Each source you find is a finding.
- **Go and Python parity.**
  - List every value computed in both languages: shapes, subjects,
    equivalence, the manifest readers, the per-item rule, the investigation
    model, the accuracy figure, and any others you find.
  - Record whether a shared fixture holds each one. One that is not held is a
    finding.
- **Honest absence.**
  - For each adapter (`compose`, `kubernetes`, `process`, `exec`) and each
    extractor, find inputs where it cannot see everything.
  - Check that Culprit then says so, rather than reporting absence (LIMITS:
    "an environment that could not be seen whole is never evidence of
    absence").
- **Gates that are not gates.** Cover the checks in `scripts/`, the hooks,
  the conformance fixtures, and the decision paths in
  `cli/internal/{isolate,verify,diverge,severity,capability}`.
  - Ask of each: does it have a test that can fail?
  - Sample by mutation: change a decision point, run the package's tests, and
    restore it. Record which mutations survive.

### 4.3 The backend and its architecture

- **The API (`api/app/`):**
  - input validation and the error envelope (LIMITS: a 422 does not say which
    value it refused);
  - pagination and limits;
  - transaction boundaries;
  - whether every write is idempotent under a duplicate submission;
  - concurrency, such as two verifications of one investigation;
  - authorisation and sessions: `api/app/auth`, agent tokens
    (`cli/internal/agentauth`), the last-admin guard, token grants, and
    revocation (LIMITS: a revoked ingest key works for up to 10 seconds);
  - CORS and CSRF for the dashboard;
  - what each role can read.
- **The database:**
  - the roles and grants against `docs/PERMISSIONS.md`;
  - `worker/app/db.py` against `api/app/db/models.py` (invariant 2);
  - constraints the code relies on but the schema does not enforce;
  - queries without an index on a path the dashboard or an agent calls;
  - migrations applied to a populated database.
- **The worker:**
  - behaviour when Redis, Postgres or the LLM is down, slow, or returns
    garbage;
  - retries and poison messages;
  - a restart in the middle of a job.
- **The agent and its transport** (`cli/internal/agent`, `transport`,
  `culprit agent`):
  - binding defaults, TLS and authentication;
  - what an unauthenticated caller can learn;
  - timeouts;
  - behaviour when the control plane is unreachable.
- **The boundaries:** the `lint-imports` contract, `boundarytest`, and the
  per-package `net/http` ban. Look for any path around them.
- **CI's own ordering.** On run 44881325932, every `publish` job built,
  attested and verified its image while `e2e (stub)` failed and `gate` went
  red. Whether `main`'s publish should wait for the tests is a finding:
  record what it would take, and its cost in wall time.

### 4.4 Security

- **Every way out is an exfiltration path.**
  - Put secret-bearing values (a DSN with a password, a bearer token, a
    private key) into configuration, environments and error conditions.
  - Follow them out through every exit:
    - CLI output and errors;
    - reports and SARIF;
    - the output of `diff` and `diagnose`;
    - captures, and anything a user is told is safe to attach to a bug
      report;
    - API responses, 422s included;
    - logs;
    - MCP tool results;
    - the narrator's prompt.
  - Any value that leaves unredacted is S1.
- **Untrusted input.** Treat all of these as untrusted:
  - everything read from the diagnosed system;
  - every MCP tool argument from an agent;
  - every `culprit.yaml`;
  - every extractor's output.

  Look for injection into:
  - the shell (the `exec` adapter, `docker`, `kubectl`);
  - SQL;
  - file paths (traversal);
  - templates;
  - the LLM prompt (instructions smuggled in through captured data, reaching
    the narrator or an agent through MCP).
- **Secrets and configuration:**
  - secrets in the repository and its history, the `.env` examples,
    `deploy/`, `infra/`, and the workflow logs;
  - the threat model in `SECURITY.md` against its tests;
  - the container images: their users, their ports, and Trivy's findings;
  - CodeQL;
  - the open Dependabot alerts, read through `gh api`. Dismiss nothing and
    bump nothing outside a brief.

### 4.5 Reliability and edge cases

Try each journey from 4.2 under each of these conditions, and record what
happens:
- an empty repository;
- a repository with no extractable intent;
- a monorepo at the walk's bounds;
- very large and non-UTF-8 values;
- a key with an empty value;
- Windows paths and line endings;
- `docker` or `kubectl` absent or denied;
- a container that exits mid-capture;
- network loss and timeouts during probes;
- a database that refuses the read-only session;
- clock skew between machines;
- an interrupted `verify`;
- duplicate and concurrent requests;
- a control plane restarted in the middle of an investigation.

Every failure must end in a clear message and a consistent state.

### 4.6 Performance

Measure rather than estimate, and record the machine. A finding names the
measurement and its spread, never a single sample.
- **The CLI:** start-up time and binary size.
- **Scale:** capture and walk time against environment size, since Culprit
  expects to diagnose large systems.
- **The dashboard:** bundle size and first load, using Phase 38's bundle probe
  run on Culprit's own frontend.
- **The API:**
  - latency on the pages the dashboard calls;
  - Culprit's own statement and N+1 probes, run against its own API
    (`just self-check` and the demo recipes show how).
- **CI:** wall time is about 13 minutes, and must not regress.

### 4.7 The interface

- **The dashboard.**
  - Render every route in `frontend/src/routes/` with realistic data, using
    the lightest stack the repository already has (the `e2e` stub
    configuration, or the quickstart).
  - Render each at 1440, 768 and 390 pixels wide, in the empty, loading,
    error, populated and overflowing states.
  - Save the screenshots to `../audit-44/screens/` and look at every one.
  - Judge each against:
    - the identity (`docs/DELIVERY_PLAN.md` §2, I1–I7): the plum page, cream
      text, violet for fills and selection, lime only for the culprit, Inter
      and JetBrains Mono, and motion of 150–220 ms with none under reduced
      motion;
    - WCAG 2.2 AA contrast and keyboard use;
    - visual hierarchy, spacing and alignment;
    - consistency between components;
    - whether each workflow is obvious to someone using it for the first
      time.
  - `check-frontend-tokens` and the hue-separation test must stay green.
- **The CLI is an interface too.** For each subcommand, review:
  - its help text and the first-run experience;
  - the wording and layout of results and errors;
  - colour, and its absence (`NO_COLOR`, output into a pipe);
  - exit codes;
  - whether every error says what to do next.
- **MCP responses, as an agent reads them.** Are they unambiguous and bounded
  in size? Do they keep facts and narration apart?

### 4.8 Tests

- **Coverage:** per Go package (`go test -cover`), and per Python package with
  the tools already installed.
- **Gaps:**
  - critical paths with no end-to-end test;
  - tests that assert a route is exercised, but not what it returns;
  - the mutation survivors from 4.2.
- **No new test framework.**

### 4.9 Readiness for the field trial

- **The documented path.** From a clean clone, follow `docs/INSTALL.md`,
  `README.md` and `docs/GUIDE.md` exactly: on Windows here, and on Linux in
  CI. Record every place they are wrong, missing or out of date, the README's
  captures included.
- **Running it for real:**
  - version reporting;
  - what a user can safely attach to a bug report;
  - what Culprit writes, and where, on the user's machine, and how to remove
    it;
  - the control plane's logging;
  - backups (`scripts/backup.sh`), and whether a restore has ever been
    tested;
  - anything that would embarrass Culprit on a stranger's repository.
- **Deploy stays paused.** For this phase, readiness covers the self-hosted
  control plane through the quickstart.
- **The field-trial runbook.** Draft, as a finding, what it must contain:
  - Culprit run in development and CI mode only, against a project the owner
    does not control;
  - nothing written to that project;
  - how a confirmed finding is recorded.

### Before stopping

- **Have `phase-auditor` re-run a sample of the VERIFIED findings:** every S1,
  and at least ten others. Mark any it cannot reproduce as RISK.
- **Write the report in handoff §5:**
  - counts by severity and by area;
  - the coverage record;
  - the S1 and S2 findings, by number;
  - the proposed batches;
  - the questions for the owner;
  - what is in `../audit-44/`.
- **Open the pull request as a draft,** run `/ci`, and mark it ready once the
  report is committed.

**Do NOT, in this part:**
- change product code, tests, workflows or dependencies;
- run the fault library locally;
- dismiss or bump anything;
- publish, release, deploy, or touch the ruleset;
- stage `shared/uv.lock`.

---

## §5. The findings register (written by part 1)

One entry per finding, numbered from F44-001, in this form:

```
F44-NNN  <one-line title>
  Area:      core, backend, security, reliability, performance,
             interface, tests, readiness or legacy
  Severity:  S1  a wrong verdict, a leaked secret, a write to the
                 diagnosed system, data loss, or a crash on the main
                 journey
             S2  wrong or misleading output, or a failure without a
                 clear message, on a path a field trial can plausibly hit
             S3  a degraded experience, performance or documentation
             S4  polish
  Evidence:  VERIFIED, RISK or UNTESTED (and why)
  Where:     file and line, command, route or job
  Shown by:  the command and its output, or the reasoning
  Proposed:  the smallest fix, and the test that would fail first
  Risk:      what the fix could break, and how CI would catch it
  Needs:     nothing, the architecture session, or the owner (and what)
```

After the register, add:
- the coverage record: what each area inspected and what it ran;
- the proposed batches, in order;
- the questions for the owner.

### The register (part 1, 2026-11-21)

Written by the part 1 run on `phase-44-audit`. Labels follow §2: **VERIFIED**
means reproduced or tested here, with the command and its output (the
commands, scripts and outputs are in `../audit-44/`); **RISK** means
reasoned from the code and not reproduced; **UNTESTED** gives the reason.
A static fact shown by a grep or a read (a doc that names a flag the code
does not have, a `needs:` list) is VERIFIED by that read. A claim about
behaviour that was only read is RISK. Where a finding came from one of the
read-only auditors, `Detail:` names its entry in `../audit-44/notes/`,
which holds the full reasoning and the line-level evidence; the register
keeps the summary. Machine for every measurement: Windows 11, 20 logical
CPUs, Git Bash, Docker 29.6.2, Go and uv as in the repository; CI is
`ubuntu-26.04` (runner image 20261116.202.1).

**Re-run by `phase-auditor`:** 20 findings: every S1 and fourteen others
(F44-001 to -006, -008 to -012, -016, -018, -020, -024, -031, -033,
-075, -090, -091), each in a fresh copy under `../audit-44/rerun/`.
Eighteen reproduced; F44-004 and F44-006 were raised from RISK to
VERIFIED by reproducing them through the binary; F44-005 only in part
(it stays RISK); F44-020 did not reproduce and is withdrawn (it was this
run's misreading). F44-009 was confirmed from the recipe, the migration
and the log, not by running the quickstart again. Results:
`../audit-44/notes/auditor-results.md`.

#### S1

```
F44-001  `culprit intent` prints an extractor's stderr unredacted
  Area:      security
  Severity:  S1
  Evidence:  VERIFIED
  Where:     cli/internal/render/render.go:88-98 and render.JSON (skip
             reasons printed as written); cli/internal/extract (the reason
             is the extractor's first stderr line). `culprit check`
             redacts the same reason.
  Shown by:  ../audit-44/edges/leak: an extractor writes "connect failed:
             postgresql://app:LeakPw77@db.internal/app DB_PASSWORD=LeakPw88"
             to stderr and exits 3. `culprit intent` (text and --format
             json): both LeakPw77 and LeakPw88 present. `culprit check`:
             "connect failed: [redacted]db.internal/app DB_PASSWORD=LeakPw88".
             The same path carries the exception text from importing the
             user's app (F44-003). Detail: 4.4-security.md S-05.
  Proposed:  route every skip reason through RedactCredentials at the one
             place a Capture is rendered (text and JSON), as check does. Test
             first: an intent render test with a DSN in a skip reason.
  Risk:      none to behaviour; a reason a user relied on reading becomes
             partly [redacted]. The render package has no tests (F44-082).
  Needs:     nothing.

F44-002  The one credential pattern misses most common secret shapes, and
         every free-text exit depends on it
  Area:      security
  Severity:  S1
  Evidence:  VERIFIED (Python, by running it; the Go twin by the CLI's output)
  Where:     shared/culprit_model/redaction.py; cli/internal/model/redact.go:25-49
  Shown by:  redact_credentials over 15 shapes: unchanged for DB_PASSWORD=x,
             POSTGRES_PASSWORD=x (the \b fails after "_"), redis://:x@h,
             ?access_token=x, ?client_secret=x, "Authorization: Bearer x",
             sk_live_…, AIza…, glpat-…, {"password": "x"}, "password: x", a
             "/" in a URL password; "hun@ter2" leaves "ter2". Only
             password=x and user:pw@ were caught. Through the binary:
             F44-001's `culprit check --format sarif` (what code scanning
             uploads) contains DB_PASSWORD=LeakPw88. Detail: 4.4-security.md
             S-01, R-01.
  Proposed:  widen the shared pattern under the shared fixture
             (shared/tests), both languages at once; the fixture's new
             rows fail first. Prefer redacting by structure where a value
             is known (a skip reason from a subprocess) over pattern only.
  Risk:      over-redaction of non-secrets in reasons; the fixture shows it.
  Needs:     the architecture session: how wide the pattern is is a claim
             about what Culprit promises (§1, criterion 3).

F44-003  `culprit check` runs the target repository's Python and writes into
         it
  Area:      security, readiness
  Severity:  S1 (a write to the diagnosed system; criterion 3)
  Evidence:  VERIFIED
  Where:     extractors/python/culprit_extract_python/discovery.py:66-89
             (imports candidates such as config.wsgi); the GUIDE's tour
             configures the extractor without --no-import; nothing sets
             PYTHONDONTWRITEBYTECODE.
  Shown by:  the GUIDE tour, followed exactly (../audit-44/scripts/
             tour-setup.sh): `culprit check` output contains
             "config.wsgi:application: KeyError: 'DATABASE_URL'" (it executed
             api/config.py), and afterwards api/__pycache__/
             config.cpython-314.pyc exists in the project. The same through
             MCP culprit_check, whose description says it reads files only.
             The auditor also reads that a Flask app may create instance/
             with a SQLite file (.gitignore:49-53). Detail: 4.7-4.9 D-03,
             4.4-security.md S-09.
  Proposed:  set PYTHONDONTWRITEBYTECODE (and sys.dont_write_bytecode) in
             the extractor's process; say plainly, in GUIDE, MCP's
             description and EXTRACTOR_PROTOCOL, that import runs the
             user's code; decide whether the field trial runs --no-import
             only. Test first: run the extractor over a fixture with a
             config module and assert no file appears.
  Risk:      none for the bytecode; the import question changes what is
             extracted.
  Needs:     the owner: whether import (code execution) is acceptable on a
             project the owner does not control (the runbook, F44-019).

F44-004  Go's RedactReading does not walk []string, so service-chosen strings
         may leave unredacted in probe, diagnose and verify JSON and MCP
  Area:      security
  Severity:  S1
  Evidence:  VERIFIED (by phase-auditor; this run's first recipe stopped at
             "no declared response fields", ../audit-44/edges/r02)
  Where:     cli/internal/model/reading.go:368-399 (cases string,
             map[string]any, []any; default copies); measured["fields"]
             (probe/http_probes.go:309), measured["audiences"]
             (auth_probes.go:118-122). The Python twin walks lists.
  Shown by:  `culprit probe -p probe.auth.token_shape --input token=<a JWT
             whose aud is postgresql://…:pw@…> --input expect_audience=other
             --format json`, no network: measured.audiences carries the DSN
             with its password; the reason line shows [redacted]
             (../audit-44/rerun/f004/probe.json). 4.4-security.md S-02.
  Proposed:  a []string case, and a shared fixture row for a list of
             strings in a reading. Test first: RedactReading on a reading
             whose fields hold a DSN.
  Risk:      none.
  Needs:     nothing.

F44-005  Agent tasks keep probe inputs (a token included) and the symptom
         verbatim, and serve them back
  Area:      security
  Severity:  S1 if confirmed
  Evidence:  RISK (partly shown: TaskCreate's model_dump keeps
             inputs.token and a DSN unchanged, api/app/agents/service.py:225,
             schemas.py:117; storing and serving it back needs the API and
             Postgres, not run)
  Where:     api/app/agents/ (agent_tasks.spec; GET /agents/{id}/tasks/{task})
  Shown by:  4.4-security.md S-03, R-03; ../audit-44/notes/auditor-results.md.
             To raise it: one Postgres API test, POST a probe task with
             inputs.token and GET it back.
  Proposed:  refuse secret-bearing inputs on the task route, or keep them
             out of the stored spec; test first: POST a task with
             inputs.token, GET it back.
  Risk:      a task that needs a token must get it another way (the agent's
             own configuration).
  Needs:     the architecture session (how an agent gets a token).

F44-006  An agent's failure reason, and its append-only audit log, take raw
         error text, the whole symptom included
  Area:      security
  Severity:  S1
  Evidence:  VERIFIED on the agent's side (by phase-auditor); the control
             plane's agent_tasks.reason leg RISK (needs the API)
  Where:     cli/cmd/culprit/agent.go, cli/internal/agent (parseSymptom's
             error quotes the symptom; reason written to the audit log,
             stderr and agent_tasks.reason)
  Shown by:  `culprit agent --tasks tasks --once` with a diagnose task whose
             from is a DSN: audit.log and outbox/t2.json both hold 'from
             "postgresql://app:AgentPw66@db.internal/app" is not a
             component' (../audit-44/rerun/f006). 4.4-security.md S-04.
  Proposed:  redact at the one place a reason leaves the agent. Test first:
             a diagnose task whose symptom holds password=…
  Risk:      the append-only log keeps whatever is already in it.
  Needs:     nothing.
```

#### Step 0, then S2

```
F44-007  Step 0: main's red push run 44881325932 was a kind image import
         that left nothing on the node
  Area:      tests (CI reliability)
  Severity:  S3 (a flaky required check, D6; no product effect)
  Evidence:  VERIFIED (both logs read; rerun green); cause UNTESTED
  Where:     scripts/check_agent_recipes.sh:73-79; e2e (stub), step "The
             agent's Kubernetes and systemd recipes"
  Shown by:  `gh run view 44881325932 --log-failed`: "FAIL: the agent image
             is not on the kind node" 1.5 s after `kind load image-archive`
             returned 0. PR run 44880245200 on the same tree, same runner
             image (ubuntu-26.04 20261116.202.1), kind v0.33.0 and
             kindest/node v1.37.0 printed the image
             ("docker.io/library/culprit-agent ci 09c259fcdc3a7 5.84MB").
             `gh run rerun 44881325932 --failed`: attempt 2 green on every
             job, gate and narration-parity included. Earlier attempt-1
             failures over 100 runs were other causes (44522173729: apt
             mirror; 44597852296: the Q42 HOSTNAME record, since fixed). The
             guard on line 79 did its job: without it the pod would have
             sat in ImagePullBackOff (run 42804120023). Logs in
             ../audit-44/logs/run-4488*.
  Proposed:  not a retry (§2). On that failure, print what would attribute
             it next time: `kind version`, `docker exec … ctr -n k8s.io
             images ls`, the archive's index.json and the import's own
             output. A mutation: delete the import, see the guard fire.
  Risk:      none; diagnostics only.
  Needs:     the architecture session: whether a first-occurrence infra
             flake with a working guard is accepted as is.

F44-008  On a push to main, images publish without waiting for the
         end-to-end checks
  Area:      backend (CI ordering)
  Severity:  S2
  Evidence:  VERIFIED (static needs: lists; run timings read)
  Where:     .github/workflows/ci-cd.yml:801-827; images.yml:210-310
  Shown by:  `build` needs test, migration-round-trip and cli only. On run
             44881325932 every publish job pushed :sha and :latest while
             e2e (stub) failed and gate went red. Detail: 4.3-backend.md B-03.
  Proposed:  publish in a job that needs `gate`, with the built images
             passed as artifacts on push and tag; a test_ci_workflow.py
             assertion "publish needs gate" fails first. Cost: about 40 s on
             main and tags only; pull requests unchanged. (Making build need
             every check instead would add about 2.5 min to every run.)
  Risk:      artifact size and retention; the release workflow's verify
             step must still find what it attests.
  Needs:     the architecture session (ruleset and release path).

F44-009  `just quickstart` over an env file from before Phase 35 dies in a
         migration with a Python traceback
  Area:      reliability, readiness
  Severity:  S2
  Evidence:  VERIFIED (on this machine)
  Where:     justfile:435-440 (backfills INVENTORY_DB_PASSWORD only);
             api/migrations/versions/a6c2e9d4f8b1_narrations.py:71,145
  Shown by:  `just quickstart` (../audit-44/logs/quickstart.log): "==>
             infra/.env.prod already exists, reusing it" … "RuntimeError:
             NARRATOR_DB_PASSWORD must be set in the environment to run this
             migration", exit 1, a 30-line traceback. UPGRADING.md:215 names
             the key for a real install; the quickstart path does not.
  Proposed:  backfill every generated key bootstrap_env.py knows, as the
             recipe already does for one; or fail before migrating, naming
             the key and the fix. Test first: a script test running the
             recipe's check over an env file without the key.
  Risk:      none; generated passwords for roles that do not exist yet.
  Needs:     nothing.

F44-010  The migration-head reader reports an Alembic merge's parents as
         extra heads
  Area:      core
  Severity:  S2 (a wrong INTENT fact)
  Evidence:  VERIFIED
  Where:     cli/internal/extract/config_keys.go:396-399 (down_revision must
             start with a quote), :300-313
  Shown by:  ../audit-44/edges/c09: a1 <- b2, a1 <- c3, d4 merges ("b2",
             "c3"). `culprit intent --format json`: component:svc
             migration_head ['b2', 'c3', 'd4']. The only head is d4; against
             a database at d4 that is a false divergence. Detail: 4.2-core.md
             C-09.
  Proposed:  read a tuple down_revision; test first with this fixture.
  Risk:      low; the Python extractor's reader is independent on purpose.
  Needs:     nothing.

F44-011  A value's format class flips on its digits: WORKERS=1 and
         WORKERS=4 are "different kinds of value"
  Area:      core
  Severity:  S2 (a misleading divergence)
  Evidence:  VERIFIED
  Where:     cli/internal/model/shape.go:275-278 (1|0 booleanish; 2-65499
             port; the port pattern stops at 65499)
  Shown by:  two process captures with WORKERS=1 and WORKERS=4, `culprit
             diff`: "[cosmetic] config:api/WORKERS … disagree about
             value_shape: string/port/short vs string/booleanish/short".
             Cosmetic here only because no source reads it; a key that is
             read rises to degrades. SHLVL is classed booleanish. Detail:
             4.2-core.md C-02.
  Proposed:  a shape rule that does not split a counter by value, held by
             the shared shape fixture. Test first: the fixture row.
  Risk:      a shape change moves recorded captures' shapes; verify
             compares like with like only within one version.
  Needs:     the architecture session (what a shape claims).

F44-012  The process adapter captures the invoking shell's own variables
  Area:      core (determinism)
  Severity:  S2
  Evidence:  VERIFIED that they are captured; RISK that verify then says
             changed_underneath
  Where:     cli/internal/capture/adapters.go:471-493
  Shown by:  `culprit env capture staging --format text` in the tour:
             config:api/SHLVL, config:api/OLDPWD, config:api/_ (and every
             other variable in the shell: 111 keys). diagnose and verify are
             separate invocations, so a different shell or launcher changes
             these between them. Same class as Q42. Detail: 4.2-core.md C-01.
  Proposed:  Q42's ruling forbids a list of names; the architecture
             session decides (a declared key set per component, or the
             manifest's INTENT keys only).
  Risk:      narrowing what is captured narrows what diff can see.
  Needs:     the architecture session.

F44-013  The Kubernetes capture reads the Deployment template only, yet
         marks the environment complete
  Area:      core (honest absence)
  Severity:  S2
  Evidence:  RISK
  Where:     cli/internal/capture/adapters.go:315-378 (Complete: true at 324)
  Shown by:  reading: a key set by the image's ENV, envFrom or a mutating
             webhook is reported missing. Detail: 4.2-core.md C-10.
  Proposed:  mark it incomplete unless every source was read; test first
             with a fixture Deployment using envFrom.
  Risk:      more "not checked" lines on Kubernetes environments.
  Needs:     nothing.

F44-014  An agent task that is claimed and never completed stays claimed
         for ever
  Area:      backend, reliability
  Severity:  S2
  Evidence:  RISK
  Where:     api/app/agents/service.py:263-333
  Shown by:  reading: nothing expires or reclaims a claim; the agent exits
             on any error and skips claimed tasks after a restart. The
             dashboard waits on "Walking the request path…". Detail:
             4.3-backend.md B-01.
  Proposed:  a claim deadline, after which the task is failed with a
             reason; test first in api/tests with a claim and a clock.
  Risk:      a slow walk past the deadline.
  Needs:     the architecture session (the deadline).

F44-015  The sign-in rate limit is one bucket for everyone behind Caddy
  Area:      backend, security
  Severity:  S2
  Evidence:  RISK
  Where:     api/app/incidents/limiter.py:20; infra/docker-compose.prod.yml:64;
             docker-compose.quickstart.yml:69
  Shown by:  reading: get_remote_address with no forwarded-allow-ips sees
             Caddy's address; ten bad sign-ins a minute lock the team out.
             LIMITS says "per address". Detail: 4.3-backend.md B-02.
  Proposed:  trust the proxy's X-Forwarded-For for the one hop; test first.
  Risk:      a spoofed header if the API is ever exposed without Caddy.
  Needs:     nothing.

F44-016  The documented path does not work from PowerShell, and on Windows
         the built binary has no .exe
  Area:      readiness
  Severity:  S2
  Evidence:  VERIFIED (the binary); RISK (a PowerShell user's path)
  Where:     justfile:4 (set shell := bash), :129 (-o bin/culprit);
             README.md:219-229; docs/GUIDE.md:269-271, :885-893
  Shown by:  `just cli-build` here wrote cli/bin/culprit, "PE32+ executable
             for MS Windows", with no extension, beside a stale culprit.exe
             from 12 November. PowerShell and an MCP client launching
             "culprit" look for culprit.exe (PATHEXT) and find the stale one
             or none. No document says Windows needs Git Bash. Detail:
             4.7-4.9 D-02.
  Proposed:  name the output with go env GOEXE; state Git Bash as a Windows
             prerequisite. Test first: a check that the recipe's output
             name has GOEXE.
  Risk:      scripts that call cli/bin/culprit on Windows.
  Needs:     nothing.

F44-017  Restore has never been tested, and the documented restore may fail
         or lose tables
  Area:      readiness, reliability
  Severity:  S2
  Evidence:  VERIFIED (no test or run restores; the documented command uses
             variables nothing sets); RISK (table loss)
  Where:     scripts/backup.sh; docs/UPGRADING.md:327-353
  Shown by:  4.7-4.9 D-09.
  Proposed:  a restore round trip in CI over the migration-round-trip
             database. Test first: that job, red on today's instructions.
  Risk:      CI time.
  Needs:     nothing.

F44-018  Nothing fails a CI run because nothing was checked
  Area:      core, readiness
  Severity:  S2
  Evidence:  VERIFIED
  Where:     cli/cmd/culprit/check.go:121-136; probe.go:115-127
  Shown by:  `culprit check` in ../audit-44/edges/empty: "No divergences. 0
             fact(s) compared across 0 subject(s)", exit 0. A diff against an
             environment the compose adapter could not see: "No
             divergences", exit 0 (it lists the gap). Detail: 4.7-4.9 D-11.
  Proposed:  a --fail-on-unchecked (or a non-zero exit when nothing was
             compared); test first.
  Risk:      a new flag; no default changes.
  Needs:     the architecture session (exit code meaning, F44-035).

F44-019  There is no field-trial runbook, and no way to record that a
         finding on a real system was confirmed
  Area:      readiness
  Severity:  S2
  Evidence:  VERIFIED (none exists)
  Where:     docs/; api/app/verifications; README.md:198
  Shown by:  the draft is in ../audit-44/notes/4.7-4.9-docs-cli-tests.md
             ("Field-trial runbook — draft"). What it must contain: Culprit
             in development and CI mode only, against a project the owner
             does not control; check, intent, env capture of a local
             process environment only, with --no-import (F44-003) and every
             output and state directory outside the project; nothing
             written to it (verify with git status in the clone after every
             step); the clone pinned to a commit; how a finding is
             confirmed (by reading the target's code and, where it can be,
             by the project's own maintainers) and recorded (the subject,
             both sources with their lines, the Culprit commit and the
             target commit, confirmed or false positive, and why).
  Proposed:  write the runbook in §7 as planned; add a way to record a
             confirmed or false-positive check finding.
  Risk:      none.
  Needs:     the owner (where findings are recorded; disclosure to the
             target project).

F44-020  WITHDRAWN: an unreachable database is NOT reported as "not granted"
  Area:      interface
  Severity:  none (withdrawn)
  Evidence:  NOT REPRODUCED by phase-auditor, and not by this run on a
             second look
  Where:     —
  Shown by:  the first run's grep joined two sections: the "Refused (1)"
             heading belonged to the config-values refusal, and the line
             below it ("api's database was not read: the database could not
             be reached") is listed under "Not checked — gaps", which is
             right. Rerun: `culprit env capture prod -f dbenv.yaml --format
             text` with the DSN at 127.0.0.1:1 and unparseable: both under
             "Not checked". Kept so the number is not reused.
  Proposed:  nothing.
  Needs:     nothing.

F44-021  `--change action:<words>` is redacted by the API but not by the CLI
  Area:      security
  Severity:  S2
  Evidence:  RISK (not reproduced: the only local investigation had no
             readings, F44-091)
  Where:     cli/cmd/culprit/verify.go; api/app/verifications
  Shown by:  4.4-security.md S-06, R-06.
  Proposed:  redact in the shared change parser. Test first.
  Risk:      none.
  Needs:     nothing.

F44-022  Some 422 bodies quote the refused value in msg
  Area:      security, backend
  Severity:  S2
  Evidence:  RISK
  Where:     api/app/investigations.py:39; subjects.py:151;
             agents/schemas.py parse_change
  Shown by:  4.4-security.md S-07, R-07 (needs the API: not run).
  Proposed:  validators name the field, not the value; test first with a
             DSN as a subject.
  Risk:      LIMITS' 422 entry changes.
  Needs:     nothing.

F44-023  Text from the diagnosed system reaches the narrator and MCP agents
         with no data framing
  Area:      security
  Severity:  S2
  Evidence:  RISK
  Where:     worker/app/narrate (prompt); cli/internal/mcp results
  Shown by:  4.4-security.md S-08. The narrator's output is checked against
             the investigation before it is stored, which bounds the harm;
             an MCP agent's is not.
  Proposed:  fence system-supplied strings as data in both, with a test that
             an instruction inside a reason is rendered as data.
  Risk:      narration wording.
  Needs:     the architecture session.
```

#### S3

```
F44-024  Two isolation mutations survive every test
  Area:      tests, core
  Severity:  S3
  Evidence:  VERIFIED
  Where:     cli/internal/isolate/isolate.go (Walk.fails, ruleOutBelow)
  Shown by:  ../audit-44/scripts/mutate.py, each restored by git checkout
             (tree clean after). Killed: V1-V5 (the verdict rules,
             model/verification.go), SEV1-2 (severity), CAP1-2 (the
             allowlist and its refusal). V2's first form only failed to
             compile and was rerun valid (killed). Survived: ISO1 (a pass no
             longer rules out the components below it) and ISO2
             (ruleOutBelow stops at the component), against
             ./internal/isolate/... and ./cmd/culprit/... .
             ../audit-44/logs/mutations.log.
  Proposed:  a walk test where a passing component has an open hypothesis
             below it; it must be ruled out, citing the reading.
  Risk:      none.
  Needs:     nothing.

F44-025  Legacy: incidents
  Area:      legacy
  Severity:  S3
  Evidence:  VERIFIED (static); "always empty" RISK
  Where:     api/app/incidents/router.py:40,52; frontend/src/routes/
             AppRoutes.tsx:61-63; infra/deploy.sh (health check)
  Shown by:  nothing writes the tables (insert grants revoked); still in the
             navigation as history; deploy's health check calls
             /api/incidents. Detail: 4.1-map.md M-01.
  Proposed:  nothing removed; the owner decides. If kept, deploy's health
             check moves to /health.
  Risk:      —
  Needs:     the owner.

F44-026  Legacy: postmortems are live, writable and tied only to incidents
  Area:      legacy
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     api/app/postmortems/router.py:65-124; AppRoutes.tsx:63,66-68
  Shown by:  a postmortem can link only to an incident, never to an
             investigation; it is in the navigation without a history mark.
             Detail: 4.1-map.md M-02.
  Proposed:  the owner decides: mark as history, or link to investigations.
  Needs:     the owner.

F44-027  Legacy: RAG memory is written only by this repository's own hooks
         and read only by the Python MCP server
  Area:      legacy
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     api/app/memory/router.py:84-234 (mounted without router-level
             auth, main.py:305); worker/app/rag
  Shown by:  worker retrieval used only by tests; mcp_server is in no
             compose file. Detail: 4.1-map.md M-03.
  Needs:     the owner (and the router's auth reviewed in the batch).

F44-028  Legacy: anomaly detection writes two outputs nothing reads
  Area:      legacy
  Severity:  S3
  Evidence:  VERIFIED (static); the load RISK
  Where:     worker/app/anomaly/job.py:62-66,412,422; worker/app/main.py:150
  Shown by:  anomalies reachable only through frozen incident joins;
             impedance readings have no read path; the binary's impedance
             probe has no metrics source. Detail: 4.1-map.md M-04.
  Needs:     the owner.

F44-029  Legacy: the ingest gateway and Redis Streams feed scoring nothing
         reads; ingested logs are never read
  Area:      legacy
  Severity:  S4
  Evidence:  VERIFIED (static)
  Where:     api/app/ingest_gateway/main.py:157-196, streams.py:9-27
  Shown by:  4.1-map.md M-05; a quickstart compose comment still promises
             "an incident within ~5 minutes".
  Needs:     the owner.

F44-030  INSTALL.md onboards services onto the telemetry path and never
         reaches the diagnostic journey
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED
  Where:     docs/INSTALL.md:135-146
  Shown by:  no mention of the agent, the project token or diagnose.
             Detail: 4.1-map.md M-06.
  Proposed:  an "after install" section that ends in a diagnosis.

F44-031  README "Status" is stale
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED
  Where:     README.md:244-261
  Shown by:  Phase 40 "in progress", 41-43 "planned". Detail: M-07, D-01.

F44-032  The root help is stale, and there is no version subcommand
  Area:      interface
  Severity:  S4
  Evidence:  VERIFIED
  Where:     cli/cmd/culprit/main.go:96-105
  Shown by:  `culprit --help`: "This build implements the INTENT plane …
             the OBSERVED plane (culprit probe). See docs/DIAGNOSTIC_PLAN.md";
             diagnose, verify, agent and mcp absent from the prose. `culprit
             version`: "unknown command"; `culprit --version` works.
             Detail: M-09.

F44-033  Two flags' help is garbled by pflag's backtick convention
  Area:      interface
  Severity:  S4
  Evidence:  VERIFIED
  Where:     cli/cmd/culprit/env.go (--sign-key), diagnose.go (--state-dir)
  Shown by:  `culprit env capture --help`: "--sign-key openssl genpkey
             -algorithm ed25519   sign the envelope with…"; `culprit diagnose
             --help`: "--state-dir culprit verify   where to keep…". pflag
             takes the first backticked text in a usage string as the
             value's name.
  Proposed:  no backticks in usage strings, or a lint over every flag.

F44-034  `culprit probe -f` does not search upward for culprit.yaml
  Area:      interface
  Severity:  S4
  Evidence:  VERIFIED (static)
  Where:     cli/cmd/culprit/probe.go:132
  Shown by:  default "culprit.yaml" vs every other command's upward search.
             Detail: M-10, D-13.

F44-035  Exit codes mean different things per command, and half the help
         texts do not state them
  Area:      interface
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     cli/cmd/culprit/*.go Long texts; docs/PROBES.md:557-565
  Shown by:  check: 0 clean, 1 findings, 2 could not run; diagnose: 0
             complete, 1 partial; env capture with nothing seen: 0. Table in
             4.7-4.9 D-12; M-11.
  Needs:     the architecture session (one convention).

F44-036  Two MCP servers are both named "culprit"
  Area:      interface
  Severity:  S4
  Evidence:  VERIFIED
  Where:     .mcp.json; docs/GUIDE.md:885-893
  Shown by:  M-08.

F44-037  This plan's §4.1 names `init`, `capture` and `pair` as top-level
         commands
  Area:      readiness (the brief)
  Severity:  S4
  Evidence:  VERIFIED (`culprit --help` lists agent, check, diagnose, diff,
             env, intent, mcp, probe, verify)
  Where:     docs/FIELD_READINESS_PLAN.md:212-213
  Shown by:  they are `agent init`, `env capture`, `agent pair`. M-12.
  Needs:     the architecture session (the plan's text).

F44-038  The worker says link_recent_changes "reads only"; it inserts
  Area:      legacy
  Severity:  S4
  Evidence:  VERIFIED (static)
  Where:     worker/app/main.py:151-154; worker/app/memory/link_job.py:30-31,95-162
  Shown by:  M-13: every 5 s, into incident_change_links, over tables nothing
             writes.
  Needs:     the owner (with F44-025).

F44-039  A telemetry entry Postgres refuses wedges its stream's drain
  Area:      backend, reliability
  Severity:  S3
  Evidence:  RISK
  Where:     worker/app/consumer.py:199-230, :91-97, :296-302
  Shown by:  B-04 (e.g. a NUL byte); logs stall behind metrics.
  Proposed:  dead-letter the entry; test first with a refused row.

F44-040  The drain lock can be released by another holder and expires under
         a slow write
  Area:      backend, reliability
  Severity:  S3
  Evidence:  RISK
  Where:     worker/app/consumer.py:287-313, :325-343
  Shown by:  B-05: unconditional delete, 30 s expiry: overlapping drains
             duplicate rows.
  Proposed:  compare-and-delete with a token.

F44-041  "Planted or real, never both" is a check-then-insert
  Area:      backend
  Severity:  S3
  Evidence:  RISK
  Where:     api/app/verifications/router.py:84-96; service.py:130-139,164-191
  Shown by:  B-06: two concurrent verifications can store both labels.
  Proposed:  a constraint, in a new migration; test first with two sessions.

F44-042  Demote, disable or a password reset does not end a session at once,
         and LIMITS does not say so
  Area:      backend, security
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     api/app/auth/dependencies.py:29-62; router.py:96-122;
             users_router.py:209-221
  Shown by:  B-07: up to 30 s for demote/disable; existing tokens work for up
             to 60 min after a password reset.
  Proposed:  a LIMITS entry now; a token version later.

F44-043  No body-size cap on /api/*; a signed route reads the whole body
         before authenticating
  Area:      backend, security
  Severity:  S3
  Evidence:  RISK
  Where:     frontend/Caddyfile:23-25; api/app/agents/dependencies.py:85-123,171-184
  Shown by:  B-08.
  Proposed:  a request_body max_size in Caddy and a check in the dependency.

F44-044  The API's error envelope has four shapes; the dashboard shows the
         raw JSON
  Area:      backend, interface
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     api/app/main.py:226; errors.py:70; agents/router.py:121;
             frontend/src/lib/api.ts:77-95
  Shown by:  B-09.

F44-045  Three paths around the boundary checks
  Area:      backend (boundaries)
  Severity:  S3
  Evidence:  VERIFIED (static); the bypasses RISK
  Where:     cli/cmd/culprit/check_test.go:266-269; worker/pyproject.toml
  Shown by:  B-10: the network allowlist lists only internal/..., so
             cmd/culprit is unchecked; it skips rather than fails when go
             list errors; the worker's provider contract omits urllib,
             http.client, voyageai, google and app.main.
  Proposed:  each made a failing case first (a mutation per gap).

F44-046  LIMITS says the agent has no transport to the control plane
  Area:      readiness (docs)
  Severity:  S3
  Evidence:  VERIFIED
  Where:     docs/LIMITS.md:1951-1957
  Shown by:  B-11; Phase 33 built it.

F44-051  SOURCE_DATE_EPOCH pins every clock, not only intent's
  Area:      core (determinism)
  Severity:  S3
  Evidence:  RISK
  Where:     cli/cmd/culprit/main.go:218-225; callers in check.go:84,111
  Shown by:  C-03: suppression expiry, investigation times, the TLS
             certificate class; before and after captures share an id.

F44-055  DNS, port and TLS observations are CONFIGURED facts that verify
         counts as change
  Area:      core
  Severity:  S3
  Evidence:  RISK
  Where:     cli/internal/capture/capture.go:556-600; network.go:40-62;
             verify/verify.go:274
  Shown by:  C-07: a transient blip during verify is an unexplained change.
  Needs:     the architecture session (which plane they belong to).

F44-057  Unreadable or too-deep parts of a repository are skipped with no
         record
  Area:      core (honest absence)
  Severity:  S3
  Evidence:  RISK
  Where:     cli/internal/extract/artefacts.go:88-111; the Node and Python
             extractors
  Shown by:  C-11.
  Proposed:  a skipped entry naming the path; test first with an unreadable
             directory.

F44-058  A migration file that does not parse is dropped, and the chain can
         still look linear
  Area:      core
  Severity:  S3
  Evidence:  RISK
  Where:     extractors/python/culprit_extract_python/migrations.py:76-77,153-157
  Shown by:  C-12: false "column not migrated" findings.

F44-063  Severity treats an edge with no criticality as background, unlike
         its own doc and graph.py
  Area:      core, parity
  Severity:  S3
  Evidence:  RISK (the code difference is static)
  Where:     cli/internal/severity/severity.go:116-128 (doc at :20-26)
  Shown by:  C-17.
  Needs:     the architecture session (which is right).

F44-064  Three values are computed in Go and Python with no shared fixture
  Area:      core (parity)
  Severity:  S3
  Evidence:  VERIFIED (static: no fixture names them; every other
             shared/tests fixture is read by both suites)
  Where:     (a) the snapshot diff: shared/culprit_model/capture_diff.py:120
             vs cli/internal/verify/verify.go:274; (b) never-render-a-value:
             render_value vs report.go:379 renderValue; (c) the request path:
             graph.py upstream_connections vs severity.go BuildGraph (which
             already disagree, F44-063)
  Shown by:  C-18.
  Proposed:  one fixture each under shared/tests.

F44-065  Four gates have no test that shows them red
  Area:      tests
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     scripts/check_schema_drift.py, check_migration_round_trip.py,
             check_agent_image.sh, fast_gates.sh
  Shown by:  C-19.
  Proposed:  a mutation test each.

F44-067  The GUIDE's tour keeps the state directory inside the project
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     docs/GUIDE.md:517,536,621,670 (--state-dir ./state); verify.go:53
  Shown by:  D-04: the code says that must never happen.

F44-068  Nothing says what Culprit leaves on a machine, or how to remove it
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED
  Where:     justfile:704-707; the state directory (default
             %LOCALAPPDATA%\culprit, shown by `culprit diagnose --help`)
  Shown by:  D-05: state dir, volumes, images, infra/.env.prod with the
             admin password in clear.

F44-069  Version reporting: every local build is 0.1.0, no commit, and the
         control plane reports no version
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED (`culprit --version`: "culprit version 0.1.0")
  Where:     VERSION; justfile:129
  Shown by:  D-06.

F44-070  What is safe to attach to a bug report is stated for a capture only
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     CONTRIBUTING.md:8-10; SECURITY.md; docs/PERMISSIONS.md:644
  Shown by:  D-07; and `culprit intent` output is not safe (F44-001).

F44-071  Control-plane logging is undocumented, and container logs are
         unbounded
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     api/app/main.py:262-280; the compose files (no logging options)
  Shown by:  D-08.

F44-072  Backup documentation is stale, and INSTALL's upgrade skips the
         backup
  Area:      readiness
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     docs/UPGRADING.md:312-322; INSTALL.md:139-145; infra/deploy.sh
  Shown by:  D-10: the table list is from the incident era.

F44-074  Errors send users to repository paths and plan jargon; there is no
         culprit.yaml reference
  Area:      interface
  Severity:  S3
  Evidence:  VERIFIED
  Where:     cli/cmd/culprit/main.go:259-262; capability.go:168
  Shown by:  with no manifest: "culprit: no culprit.yaml found here or in any
             parent directory. Create one describing your components, or
             pass -f. See docs/EXTRACTOR_PROTOCOL.md" (an extractor author's
             document, not a manifest reference). D-15.

F44-075  `culprit mcp` answers are unbounded and each is sent twice
  Area:      interface
  Severity:  S3
  Evidence:  VERIFIED
  Where:     cli/internal/mcp/mcp.go:102-110
  Shown by:  ../audit-44/scripts/mcp_session.py: culprit_system_model on a
             two-component manifest returned 19,516 bytes, the document as
             content text and again as structuredContent. D-16.
  Proposed:  one copy, and a bound with a truncation notice.

F44-077  The Python MCP server's culprit_coupled_files answers from
         Culprit's own repository file
  Area:      legacy
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     mcp_server/config.py:31; tools.py:399-432
  Shown by:  D-18.
  Needs:     the owner (with F44-027).

F44-081  The documented paths have no end-to-end test; some e2e route tests
         assert only that the page rendered
  Area:      tests
  Severity:  S3
  Evidence:  VERIFIED (static)
  Where:     .github/workflows; frontend/e2e/tour.spec.ts:58-61,137-142
  Shown by:  D-22: no CI run of the GUIDE tour, install.sh, backup and
             restore, a third-party repository, or Windows.

F44-083  culprit.yaml can run any command, and the docs say otherwise
  Area:      security
  Severity:  S3
  Evidence:  VERIFIED (static); with F44-003 shown
  Where:     an extractor's command (any argv, run by default);
             EXTRACTOR_PROTOCOL.md §7; MCP culprit_check's description
  Shown by:  S-09: "Reads files only". docker and kubectl arguments have no
             "--" before positional names.
  Proposed:  say it: a culprit.yaml is code, as a Makefile is.

F44-084  CLI errors echo raw input
  Area:      security
  Severity:  S3
  Evidence:  RISK
  Where:     e.g. "--input %q", "%q is not a URL" (cli/cmd/culprit/probe.go)
  Shown by:  S-10.

F44-085  `just up` publishes Postgres, Redis, Grafana and Tempo on every
         interface, with known credentials
  Area:      security
  Severity:  S3
  Evidence:  VERIFIED (static); RISK (reachability)
  Where:     infra/docker-compose.yml
  Shown by:  S-11.
  Proposed:  bind to 127.0.0.1.

F44-086  Nothing refuses a placeholder JWT_SECRET_KEY at start-up
  Area:      security
  Severity:  S3
  Evidence:  RISK
  Where:     api/app (settings)
  Shown by:  S-12.

F44-087  One secret-scanning alert is open, and /ci does not gate on secret
         scanning
  Area:      security
  Severity:  S3
  Evidence:  VERIFIED (read through gh api; nothing dismissed)
  Where:     alert #1, stripe_api_key, a planted fixture at
             cli/internal/capture/capture_test.go:31
  Shown by:  S-13. Code-scanning and Dependabot: 0 open.
  Needs:     the owner (dismissing an alert).

F44-091  `verify` on an investigation with no readings fails with an
         internal-sounding message
  Area:      interface
  Severity:  S3
  Evidence:  VERIFIED
  Where:     cli/cmd/culprit/verify.go
  Shown by:  `culprit verify inv-49e9046ba15924f9 … --change action:…`:
             "culprit: the verification does not validate: verification
             ver-… re-runs nothing", exit 2. It should say there was nothing
             to re-measure and why.
```

#### S4

```
F44-047  No write is idempotent by key; two concurrent create-user calls
         answer 500, not 409
  Area: backend · Severity: S4 · Evidence: RISK · Where: api/app/auth/users_router.py ·
  Shown by: 4.3-backend.md B-12 · Proposed: catch the unique violation as 409.

F44-048  The OpenAPI schema and Swagger UI are served without
         authentication
  Area: security · Severity: S4 · Evidence: VERIFIED (static) · Where: api/app/main.py ·
  Shown by: B-13 · Needs: the owner (a public schema may be intended).

F44-049  The audit-log route is unbounded, and the investigations list sorts
         on unindexed columns
  Area: performance · Severity: S4 · Evidence: VERIFIED (static) · Where: B-14 ·
  Shown by: small at trial scale.

F44-050  CORS origins are split on "," without trimming
  Area: backend · Severity: S4 · Evidence: VERIFIED (static) · Where: api/app/main.py (B-15).

F44-052  capture_id hashes the absolute manifest path
  Area: core · Severity: S4 · Evidence: VERIFIED (static) ·
  Where: cli/internal/extract/orchestrator.go:310-324; capture.go:691 ·
  Shown by: C-04: the same tree in two clones (or Windows and Linux) has
  different ids. intent and check run twice here were identical once ids and
  times were removed (../audit-44/scripts/canon.py).

F44-053  Manifest validation reports the first invalid entry in map order
  Area: core · Severity: S4 · Evidence: RISK · Where: cli/internal/extract/environments.go:254,337,349 (C-05).

F44-054  A latency reading's budget is found by ranging over a map
  Area: core · Severity: S4 · Evidence: RISK · Where: verify/verify.go:260-267;
  isolate/isolate.go:1108-1116 (C-06).

F44-056  The Python extractor puts absolute paths in skip reasons
  Area: core · Severity: S4 · Evidence: VERIFIED (the tour's output names
  C:\Users\… paths) · Where: extractors/python/culprit_extract_python/cli.py:285,358-364 (C-08).

F44-059  One non-UTF-8 .py file skips a whole want in the Python extractor
  Area: core · Severity: S4 · Evidence: RISK · Where: static_scan.py:90-91,247-248 (C-13).

F44-060  The adapters handle invalid variable names differently; LIMITS says
         all drop them
  Area: core · Severity: S4 · Evidence: VERIFIED (static) · Where: adapters.go:561-564,596-599 (C-14).

F44-061  Image-digest errors are swallowed; packages without a version
         vanish without a skip
  Area: core · Severity: S4 · Evidence: RISK · Where: adapters.go:206-211,400-418 (C-15).

F44-062  The --no-plugins skip names no component
  Area: interface · Severity: S4 · Evidence: VERIFIED (static) · Where: orchestrator.go:175-183 (C-16).

F44-066  Two doc comments name what the code does not do
  Area: core · Severity: S4 · Evidence: VERIFIED (static) · Where: model/shape.go:184
  (a fixture that does not exist); dbsession/session.go:41 (C-20).

F44-073  No help examples outside probe; probe's target list omits http:
         subjects
  Area: interface · Severity: S4 · Evidence: VERIFIED (static) · Where: cli/cmd/culprit/*.go (D-14).

F44-076  GUIDE says MCP answers "carry no prose"; they carry fixed sentences
  Area: interface · Severity: S4 · Evidence: VERIFIED · Where: docs/GUIDE.md:915 (D-17) ·
  Shown by: the MCP session's answers; facts and narration are still apart.

F44-078  Tour traps: `culprit verify <id>` is a redirect in bash, and the
         tour's manifest is not the captures'
  Area: readiness · Severity: S4 · Evidence: VERIFIED (static) · Where: GUIDE.md:388,536,670 (D-19).

F44-079  README captures are not re-rendered by CI
  Area: readiness · Severity: S4 · Evidence: RISK · Where: scripts/render_captures.py (D-20).

F44-080  `just --list` shows only the last comment line of each recipe
  Area: interface · Severity: S4 · Evidence: RISK · Where: justfile:202-203,243-244 (D-21).

F44-082  cli/internal/render has no test
  Area: tests · Severity: S4 · Evidence: VERIFIED · Where: cli/internal/render ·
  Shown by: `go test -cover ./...`: "render coverage: 0.0% of statements" (F44-001 lives there).

F44-088  The frontend image runs Caddy as root
  Area: security · Severity: S4 · Evidence: VERIFIED (static) · Where: frontend/Dockerfile:48-56 (S-14).

F44-089  The security-doc checker holds only "cannot" claims, and checks only
         that the named test exists
  Area: tests · Severity: S4 · Evidence: VERIFIED (static) · Where: scripts/check_security_doc.py (S-15).

F44-090  A .env.example key with invalid UTF-8 becomes a subject with U+FFFD
  Area: core · Severity: S4 · Evidence: VERIFIED · Where: the .env.example reader and subjects.build ·
  Shown by: ../audit-44/edges/weird: key bytes FF FE "BADKEY" gave
  config:svc/\ufffd\ufffdBADKEY, a subject no environment can match. Large
  (2 MB), empty, Latin-1 and CRLF values were handled (exists facts, shapes,
  no crash).

F44-092  The quickstart prints the admin password, and pulls an unpinned
         curlimages/curl:latest
  Area: security · Severity: S4 · Evidence: VERIFIED (static) · Where: justfile (quickstart) ·
  Shown by: 4.7-4.9 notes ("also noted").

F44-093  Every image build depends on sum.golang.org being up
  Added by batch 3's step 0 (2026-11-24); batch 4's to rule (Q49's ruling,
  2026-11-26). Nothing changed for it in batch 3.
  Area: readiness · Severity: S4 · Evidence: VERIFIED · Where: frontend/Dockerfile
  (xcaddy build) ·
  Shown by: main's push run 45425513632 on 760cdfd, e2e (none)'s quickstart:
  "verifying module: github.com/caddyserver/caddy/v2@v2.11.7: ... reading
  https://sum.golang.org/tile/8/0/x281/715: stream error: stream ID 3;
  INTERNAL_ERROR; received from peer". No input moved; attempt 2 green. An
  outage of the Go checksum database fails the quickstart, e2e and the image
  build. Proposed (for the review): vendor or cache Caddy's module graph, or
  a sum-database policy; not a retry.

F44-094  "Only RAG reaches Voyage" does not hold the narrator
  Added by the review of batch 4 (2026-12-07); batch 5.
  Area: tests · Severity: S4 · Evidence: VERIFIED · Where: worker/pyproject.toml ·
  Shown by: `import voyageai` planted in app/narrate/__init__.py; lint-imports
  kept all 8 contracts. The contract's sources omit app.narrate.

F44-095  A command may import any network package but the three named
  Added by the review of batch 4 (2026-12-07); batch 5.
  Area: tests · Severity: S4 · Evidence: VERIFIED ·
  Where: cli/cmd/culprit/check_test.go (TestTheNetworkBoundaryIsAnAllowlist) ·
  Shown by: `import _ "net/rpc"` planted in cmd/culprit; the test passed.
  net/rpc links net. The check on commands matches net, net/http and
  crypto/tls by name.

Added by batch 5's screens (2026-12-07): the screenshots of record are the
`screens` artifact of run 47875067592 (a copy is in ../audit-44/b5/screens4/).
Judged by the run, with F44-097, -098, -099, -116 and -117 checked by hand;
the review of batch 5 looked at F44-116 to F44-119 itself. Area: interface.
Batch 7 closes those on screens it retires; batch 8 takes the rest.

F44-096  The screens harness drew no state but populated (its first run)
  Severity: S2 · Evidence: VERIFIED · Shown by: run 47863697466: every
  synthetic state a byte copy of the populated one. Closed in batch 5, in the
  harness.

F44-097  A postmortem shows the embedding library's raw exception, with a
         Retry that cannot succeed; the list's "embedding failed" gives no
         reason
  Severity: S3 · Evidence: VERIFIED · Shown by: postmortem--populated--*,
  postmortems--populated--*

F44-098  Literal backticks in the investigation's Verification panel
  Severity: S3 · Evidence: VERIFIED · Shown by: investigation-*--populated--*
  (Verifications.tsx:159)

F44-099  "Culprit cannot yet re-run an investigation" beside a panel saying
         culprit verify does
  Severity: S3 · Evidence: VERIFIED · Shown by:
  investigation-partial/boundary--populated--*. The sentence is only in the
  e2e seeds (api/tests/data/investigations/), which are stale; no current code
  writes it.

F44-100  The root headline breaks mid-token at 390 and 768 px
  Severity: S3 · Evidence: VERIFIED · Shown by:
  investigation-*--populated--390, --768

F44-101  The partial statement is a chain of colon-joined clauses
  Severity: S3 · Evidence: VERIFIED · Shown by:
  investigation-partial--populated--*

F44-102  Copy names "Settings → Agents"; the navigation has no Settings
  Severity: S4 · Evidence: VERIFIED · Shown by: investigations--*

F44-103  Lime in the logo (I2); display-size mono; a violet "complete" badge
  Severity: S4 · Evidence: VERIFIED/RISK · Shown by: the header;
  investigation-complete--*

F44-104  The fault tree comes last, over 1,000 px down at 390 and 768; the
         symptom is shown twice
  Severity: S4 · Evidence: VERIFIED · Shown by:
  investigation-*--populated--390, --768

F44-105  Narration's inline evidence chips break reading
  Severity: S4 · Evidence: VERIFIED · Shown by: investigation-*--populated--*

F44-106  "Reported by simulated."; the postmortem excerpt is its template's
         headings
  Severity: S4 · Evidence: VERIFIED · Shown by: postmortems--populated--*

F44-107  Services: ingest keys unheaded; classification shown twice; wrapping
         differs per card at 390
  Severity: S3 · Evidence: VERIFIED · Shown by:
  settings-services--populated--*

F44-108  Placeholders look close to entered values
  Severity: S4 · Evidence: RISK · Shown by: the create forms

F44-109  Disabled primary buttons give no reason; dim labels
  Severity: S4 · Evidence: RISK · Shown by: the create forms

F44-110  Create forms and badges are built differently from page to page
  Severity: S4 · Evidence: VERIFIED · Shown by: settings-*--populated--*

F44-111  Incidents: an empty detail pane, and a doubled border
  Severity: S4 · Evidence: VERIFIED · Shown by: incidents--*

F44-112  The 404 page drops the navigation
  Severity: S4 · Evidence: VERIFIED · Shown by: not-found--*

F44-113  The login card moves when its error appears; the error is lower-case
  Severity: S4 · Evidence: VERIFIED · Shown by: login--error--*

F44-114  Small muted text that looks below AA (the in-page computation found
         none)
  Severity: S4 · Evidence: RISK · Shown by: several routes

F44-115  Mono metadata is lower-case and not letter-spaced (I3)
  Severity: S4 · Evidence: RISK · Shown by: several routes

F44-116  Investigation pages: unbroken text escapes its panels, over the
         sidebar
  Severity: S2 · Evidence: VERIFIED · Shown by:
  investigation-*--overflowing--*: 719, 527 and 375 px of sideways overflow at
  390, 768 and 1440.

F44-117  Incidents says "0 incidents ... there are none" while it is loading,
         and beside "Couldn't load incidents."
  Severity: S2 · Evidence: VERIFIED · Shown by: incidents--loading--*,
  incidents--error--*

F44-118  Investigations says "No agent is paired" when /api/agents failed
  Severity: S2 · Evidence: VERIFIED · Shown by: investigations--error--*

F44-119  A missing postmortem is "Couldn't load", with Try again and no way
         back
  Severity: S2 · Evidence: VERIFIED · Shown by: postmortem--empty--*

F44-120  Every error state prints "Internal Server Error" and offers only Try
         again
  Severity: S3 · Evidence: VERIFIED · Shown by: *--error--* (7 routes at 3
  widths)

F44-121  Postmortems, services and investigations push past the screen at 390
         and 768
  Severity: S2 · Evidence: VERIFIED · Shown by: 651, 526, 285, 160 and 147 px
  of sideways overflow (the manifest).

F44-122  Long lists are unbounded; postmortems shows no count
  Severity: S3 · Evidence: VERIFIED/RISK · Shown by:
  settings-services--populated--390 is 102,539 px tall. RISK: postmortems
  beyond 20 are dropped silently.

F44-123  Services and users say nothing when empty; services reports one of
         three failed calls
  Severity: S3 · Evidence: VERIFIED/RISK · Shown by:
  settings-services--empty--*, settings-users--empty--*

F44-124  A missing investigation looks like an error
  Severity: S3 · Evidence: VERIFIED · Shown by: investigation--empty--*

F44-125  Narration items are joined with no separator
  Severity: S4 · Evidence: RISK · Shown by: investigation-*--populated--*

F44-126  The empty-state graticule crosses its text
  Severity: S4 · Evidence: VERIFIED · Shown by: *--empty--*

F44-127  Postmortems' empty copy sends a user to Incidents
  Severity: S4 · Evidence: VERIFIED · Shown by: postmortems--empty--*

F44-128  The login error is the API's wording, "invalid username or password"
  Severity: S4 · Evidence: VERIFIED · Shown by: login--error--*

F44-129  The MCP bound's tests let an answer up to 200 bytes over it through
  Severity: S4 · Evidence: VERIFIED · Shown by: the review of batch 5: at
  cli/internal/mcp/bound.go:106, `over <= 200` kept every test green; `over <=
  1000` turned one red. The 40,000 is held to the item, not the byte. Area:
  tests. Batch 6a.

F44-130  The JWT key's length is not held in bytes
  Severity: S4 · Evidence: VERIFIED · Shown by: the review of batch 6a: at
  api/app/auth/config.py:14, counting characters instead of UTF-8 bytes kept
  all four tests in test_jwt_secret_length.py green. RFC 7518 counts bits, so a
  key with multi-byte characters is judged wrongly. Area: tests. Batch 6b.

F44-131  An absolute component root is joined to culprit.yaml's directory
  Severity: S4 · Evidence: VERIFIED · Shown by: batch 6b's run, found on the
  way: cli/internal/extract/manifest.go:470 joins `root` to the manifest's
  directory even when it is absolute, so `/srv/app` becomes
  `<manifest dir>/srv/app`. docs/MANIFEST.md says roots are relative; nothing
  refuses one that is not. The runbook works round it with a relative path.
  Area: manifest. Batch 6b, continued.

F44-132  The fault library's n-plus-one-shared can go inconclusive on one
         slow sample
  Severity: S3 · Evidence: VERIFIED · Shown by: run 48070977669 attempt 1, job
  147493619965: verify's re-measured GET /products/details had its slowest of
  50 samples at 25.9 ms against a 25 ms budget (median 5.7 ms over the route's
  93 passing readings), so the judge answered inconclusive where the case
  expects verified. Measured as ruled: once in 48 runs since 2026-11-26.
  Area: tests (D6). Batch 7, under Q59.

F44-133  The e2e (none) job met the login limit
  Severity: S3 · Evidence: VERIFIED · Shown by: run 48070977669 attempt 1:
  agent_e2e_test.go:55, admin login 429, after batch 6b's /version step added
  a sign-in. Fixed in batch 6b, continued (the step reuses a session; a step
  counts sign-ins). The browser journeys still reach 10 of 10 in a minute:
  batch 7, under Q60.
```

Every number from F44-001 to F44-133 is used once; numbers follow the
order the findings were drafted, so a few S3 and S4 entries sit out of
numeric order in their block. F44-093 was added in batch 3, F44-094
and F44-095 by the review of batch 4, F44-096 to F44-128 by batch 5's
screens, F44-129 by the review of batch 5, F44-130 by the review of
batch 6a, F44-131 by the review of batch 6b's first part, and F44-132
and F44-133 by the review of batch 6b, continued.

### Coverage record

| Area | Inspected | Ran |
|---|---|---|
| Step 0 | run 44881325932's failed log and both e2e (stub) job logs; 100 runs' attempt history | `gh run rerun 44881325932 --failed`: attempt 2 green on every job |
| Baseline | — | `just lint`, `typecheck`, `lint-imports`, `check-schema-drift`, `test` (1998 passed, 6 skipped; worker 93; mcp_server 21; extractors 39), `check_coupled_files.py`, `cli-test` (18 packages), `cli-build`, `culprit check --fail-on=breaks_request_path`, `LLM_PROVIDER=none culprit check`: all exit 0 |
| 4.1 map | every subcommand, API package, worker job, MCP tool (both servers), route, extractor, recipe and workflow job (inventory tables in notes/4.1-map.md); the five legacy surfaces | `culprit --help` and each subcommand's help; MCP tools/list |
| 4.2 core | determinism sources, the parity table, every adapter and extractor for honest absence, the gates (notes/4.2-core.md) | intent, check and check --format sarif twice each, canonicalised: identical. 13 mutations (11 kinds), restored. Honest absence: compose with no project and with no docker, diff against the unseen side. Not run: the journeys through the demo stack, the agent and MCP against the stack (CI's fault library and e2e run them: run 44881325932 attempt 2, fault-library 1-4 and e2e green) |
| 4.3 backend | api, database roles (agent, verification, narrator against PERMISSIONS.md; not all 19), worker, agent and transport, boundaries, CI ordering (notes/4.3-backend.md) | nothing (read only) |
| 4.4 security | redaction, every exit, injection, secrets in the tree, SECURITY.md against its tests, Dockerfiles, alerts through gh api (notes/4.4-security.md) | secrets through capture, text capture, diff, diagnose (text, json, state dir), probe, MCP: no leak. Four malformed and unreachable DSNs: no leak. The extractor-stderr leak (F44-001) and the pattern (F44-002) reproduced. Not run: a full git log -p sweep, Trivy, the API-side recipes |
| 4.5 reliability | — | no manifest, empty repo, invalid kind, version 2, broken YAML, non-UTF-8 / 2 MB / empty / CRLF values, NO_COLOR and a pipe (no ANSI at all), docker absent, compose project absent, unreachable and unparseable DSNs, verify with no readings. Not run: kubectl denied, mid-capture exit, clock skew, interrupted verify, concurrent requests, a control-plane restart (need the stack) |
| 4.6 performance | — | `culprit --version` n=20: min 50, median 56, max 95 ms. `culprit check` on this repository n=5: min 7.0, median 7.3, max 9.0 s. Binary 13,963,776 bytes (Windows, -s -w). Dashboard build: index JS 478.81 kB (147.52 kB gzip), CSS 64.23 kB (23.68 kB gzip): about 171 kB first load against the 200,000-byte budget, which `culprit check` passes. Not measured: capture and walk time against environment size, API latency, the statement and N+1 probes on Culprit's own API (need the stack) |
| 4.7 interface | the CLI's help and errors, MCP answers (notes/4.7-4.9) | the MCP session; the CLI cases above. **The dashboard was not rendered: UNTESTED.** The quickstart failed here (F44-009), and the screenshot script, which signs in with the quickstart's admin account, was refused by this session's permission classifier (it reads infra/.env.prod). No screenshot was taken |
| 4.8 tests | test inventory; e2e assertions (notes/4.7-4.9) | `go test -cover ./...`: cmd/culprit 73.3, agent 42.1, agentauth 82.8, capability 77.6, capture 74.0, dbsession 11.7, check 68.8, diverge 42.7, extract 80.3, isolate 86.7, mcp 81.8, model 77.9, probe 80.2, guardedhttp 8.8, report 52.2, severity 71.3, transport 29.3, verify 84.2, render 0.0, boundarytest 0.0 (each package's own tests only). Python coverage: not measured |
| 4.9 readiness | INSTALL, README, GUIDE, backup, what is written where | the GUIDE tour steps 0-2 on Windows (Git Bash): check, two captures, diff, as documented; output as the GUIDE describes. Not run: install.sh, the Linux fresh clone, steps 3 onward |

### Proposed batches, in order

1. **S1 and security** (one area): F44-001, -002, -003, -004, -005, -006,
   -021, -022, then -083, -084. The redaction fixture first; it holds
   both languages.
2. **Correctness of facts**: F44-010, -011, -012 (after the ruling),
   -013, -057, -058, -063, -064, -090.
3. **Reliability and the backend**: F44-009, -014, -015, -039, -040,
   -041, -042, -043, -044, -047, -050, and F44-008 with the ruleset.
4. **Tests and gates**: F44-024, -045, -065, -082, -089, and F44-007's
   diagnostics.
5. **The interface**: the dashboard audit not done here (4.7) first, then
   F44-018, -032, -033, -034, -035, -074, -075, -091, -073, -076.
6. **Documentation and the first run**: F44-016, -017, -019 (the
   runbook), -030, -031, -046, -067 to -072, -078 to -081, -037.
7. **Legacy**: F44-025 to -029, -038, -077, after the owner's decision.

### Questions for the owner

1. **Code execution on the target (F44-003).** May the field trial import
   the target's Python (runtime introspection), or does it run
   `--no-import` only?
2. **Legacy surfaces (F44-025 to -029, -038, -077).** Keep, mark as
   history, or retire: incidents, postmortems, RAG memory and the Python
   MCP server, anomaly detection, the ingest gateway.
3. **Secret-scanning alert #1 (F44-087).** Dismiss it as a test fixture,
   and should `/ci` gate on secret scanning?
4. **The dashboard audit (4.7).** Allow the screenshot run to sign in with
   the quickstart's admin account (it reads `infra/.env.prod`), or brief
   another way to render the routes; and regenerate or patch this
   machine's `infra/.env.prod` (F44-009).
5. **Publishing (F44-008).** Should `main`'s publish wait for `gate`, at
   about 40 s on `main` and tags?
6. **Where a confirmed field finding is recorded, and disclosure to the
   target project (F44-019).**

---

## §6. Batches (written by the reviews)

The review that rules on each batch writes that batch's brief here.

### Review of part 1 — the audit, merged as `6f64f69` (PR #71), 2026-11-23

**Accepted.** The register is sound: every S1 reproduced here, and the audit
says plainly what it could not reach. The batches below are the plan; the
owner's two questions are put to him and do not block batch 1.

**CI.** Read by id from GitHub's API:
- 44887167519 on `3f171f1` (the merge result) and 44888134489 on the report,
  `210d107`: success on every job; `publish` and `deploy` skipped, as on every
  pull request.
- `main`'s push run 45125493937 on `6f64f69`: success on every job (25;
  `deploy` skipped), `narration-parity` and `gate` included.
- **Step 0.** 44881325932's red `e2e (stub)` was kind's image import ending
  without error but leaving nothing on the node (attributed from the log by
  Claude Code); attempt 2 is green on every job. Accepted as F44-007:
  diagnostics on that path, not a retry.
- **Every commit is Verified:** `95e1e77`, `3f171f1`, `210d107` and the merge
  `6f64f69`.

**Reproduced here,** with a binary built from `6f64f69` (Go 1.27.0) and the
inputs in `../audit-44/`, each password planted by the test:
- **F44-001:** `culprit intent`, text and JSON, printed `LeakPw77` and
  `LeakPw88` from an extractor's stderr.
- **F44-002:** the shared pattern redacted 2 of 15 common shapes
  (`DB_PASSWORD=`, `?access_token=`, `Bearer`, `redis://:pw@`, provider
  prefixes and JSON all passed); `culprit check --format sarif` kept
  `DB_PASSWORD=LeakPw88`.
- **F44-003:** `culprit check` with the Python extractor as the GUIDE
  configures it imported a fixture's `config.wsgi` and left three `.pyc` files
  in the project.
- **F44-004:** `probe.auth.token_shape --format json` carried a DSN with its
  password in `measured.audiences`, while the reason line was redacted.
- **F44-005:** read, not run: a probe task's `inputs` are stored in
  `agent_tasks.spec` as given and served back by `GET
  /agents/{id}/tasks/{task}`.
- **F44-006:** `culprit agent --once` wrote `AgentPw66` to its audit log, its
  outbox and its stderr.

**Rulings on the questions for the architecture session:**
- **F44-002, how wide the pattern is.** Two layers, written into `SECURITY.md`
  and LIMITS as the promise. Values Culprit reads as configuration are shown
  only as shapes unless granted (unchanged, structural). Free text that comes
  from outside Culprit is redacted at its one exit by the shared pattern, and
  the pattern's coverage is exactly the fixture's rows. LIMITS names what no
  pattern can catch: a bare secret with no key, scheme or known prefix.
- **F44-003 and the owner's question 1.** Culprit never writes into a project
  it reads. **The field trial runs `--no-import`:** import mode executes the
  project's own code, which on a stranger's project can write, connect or send
  anything. The product's default is unchanged; the docs say plainly what
  import mode does.
- **F44-005, how an agent gets a token.** Secrets never travel through the
  control plane. The probe catalogue declares which inputs carry a secret; the
  task route refuses them, naming the `_env` alternative; the agent reads the
  secret from its own environment (`token_env` already exists).
- **F44-023.** Text from the diagnosed system is data: fenced as quoted data
  in the narrator's prompt, and in MCP results only ever in structured fields.
- **F44-087 and question 3.** Dismiss secret-scanning alert #1 as a test
  fixture, with the evidence; `/ci` reports no run green while a
  secret-scanning or code-scanning alert is open.
- **F44-008 and question 5.** Yes: `main`'s and a tag's publish waits for
  `gate`. About 40 seconds is a fair price for never publishing an image whose
  tests failed. Batch 3.
- **Question 4, the dashboard.** The screens are rendered in CI, not on the
  laptop: a hand-started job on the batch's branch, using the e2e stack's own
  generated admin, uploading the screenshots as an artifact. No local
  credentials, Linux as the reference, nothing for the laptop's memory. Batch
  5's first step. `infra/.env.prod` on the laptop is never regenerated:
  F44-009's fix only adds missing keys (batch 3).
- **F44-012, F44-055 and F44-063** are ruled in batch 2's brief. Batch 1 takes
  F44-012's measurement (decision 8).

**Put to the owner,** not blocking batch 1:
- **The legacy surfaces** (F44-025 to F44-029, F44-038, F44-077): keep, mark
  as history, or retire. Retiring removes code, routes and screens, never
  stored data.
- **Where a confirmed field finding is recorded, and how it is disclosed** to
  the target project (F44-019).

**The batches,** as part 1 proposed them, in this order: 1 security (below); 2
correctness of facts; 3 reliability and the backend, with F44-008 and F44-009;
4 tests and gates, with F44-007's diagnostics; 5 the interface, the
dashboard's screens first; 6 documentation and the first run, with the runbook
(F44-019); 7 legacy, after the owner. F44-020 stays withdrawn. Each review may
move a finding between batches.


### Batch 1 — secrets stay in (brief, 2026-11-23)

**Findings:** F44-001, -002, -003, -004, -005, -006, -021, -022, -023, -082,
-083, -084 and -087. Branch `phase-44-b1`, from `origin/main`; its first
commit is this review.

**Decided:**
1. **Write the promise first.** `SECURITY.md` and LIMITS state the two layers
   above, and what no pattern can catch.
2. **The pattern (F44-002),** widened under one fixture in `shared/tests/`
   that Go and Python both read, its new rows failing first. It covers:
   - a key whose name contains a credential word as one of its parts, in any
     case and after `_`, `-` or `.` (password, passwd, pwd, secret, token,
     apikey or api_key, access_key, private_key, credential, auth), with `=`,
     `:` or JSON quoting;
   - URL userinfo, the password running to the last `@` before the host,
     `:pw@` included, and query parameters with credential-word names;
   - `Authorization` values and `Bearer` and `Basic` credentials, and PEM
     private-key blocks;
   - the provider token prefixes well known enough to be formats: `sk_live_`,
     `sk_test_`, `ghp_`, `gho_`, `ghs_`, `github_pat_`, `glpat-`, Slack's
     `xox` tokens, `AKIA` keys and `AIza` keys.
   - The fixture also has a section of strings that must survive (subjects,
     digests, URLs without credentials) and a section of accepted
     over-redactions, each with a `why`. A subject or a digest is never
     redacted.
3. **Every exit through it, held by one canary test** (F44-001, -004, -006,
   -021, -022, -084). Fix each exit at its one place: render's skip reasons
   (with render's first tests, F44-082); `RedactReading` walking `[]string`,
   with a shared fixture row; the agent's failure reason; `--change action:`;
   422 messages, which name the field and never the value; CLI errors that
   echo input.
   - **The canary:** plant a distinct secret in every input class (an
     extractor's stderr, a probe input and a measured list, an agent task's
     symptom, a change action, a manifest value, a bad CLI argument, a refused
     API body), run every command and route, and assert no planted secret
     appears in stdout, stderr, any file written (reports, SARIF, captures,
     the audit log, the outbox) or any response body. One test in Go and one
     in the API's suite.
   - **Its mutation:** remove one exit's redaction; the canary goes red.
4. **Secrets never travel through the control plane (F44-005).** The probe
   catalogue declares, on the input itself, which inputs carry a secret; the
   catalogue mirror carries the declaration to the API. The task route refuses
   a task that sets one, with a 422 naming the field and its `_env`
   alternative. Tasks stored before this keep what they were given:
   `docs/UPGRADING.md` says so and how to find them; nothing is deleted.
5. **Culprit never writes into the project it reads (F44-003).** Every
   extractor runs with `PYTHONDONTWRITEBYTECODE=1`, and the Python extractor
   sets `sys.dont_write_bytecode` before any import.
   - **Its canary:** snapshot a fixture project's tree (paths, sizes, hashes)
     before and after `intent` and `check` in import mode, and require it
     unchanged. Mutation: drop the variable; the canary goes red.
   - `docs/GUIDE.md`, `docs/EXTRACTOR_PROTOCOL.md` and the MCP tool
     descriptions say plainly that import mode runs the project's code;
     `culprit_check` no longer says it only reads files.
6. **System text is data (F44-023).** In the narrator's prompt, every string
   from the diagnosed system sits inside one fenced block that the
   instructions name as quoted data. In MCP results it appears only in
   structured fields, never inside the fixed sentences, and the tool
   descriptions say those fields are untrusted. Test: a reason holding an
   instruction appears only inside the fence or the field.
   `narration-parity`'s checks do not change.
7. **The rest of the batch.**
   - **F44-083:** the docs say a `culprit.yaml` runs its commands as the user,
     so a manifest is reviewed like code; any MCP tool that can run a manifest
     command says so.
   - **F44-087:** dismiss secret-scanning alert #1 with `gh api` as
     `used_in_tests`, with a one-line evidence comment, and read it back.
     `/ci` reads the open secret-scanning and code-scanning alerts and does
     not report a run green while one is open.
8. **For batch 2, measure only (F44-012):** capture the process environment
   from Git Bash, from PowerShell and inside the demo's order-service
   container; diff the key sets and values; for each key that varies, record
   whether its value equals one the OS reports about the process (hostname,
   working directory, executable path). Change nothing.

**Do NOT:**
- change a verdict rule, the shapes Culprit shows, or `narration-parity`;
- widen a grant, or add a dependency (a secret-scanning library included);
- rewrite or delete a stored task or an audit-log row: append-only stays
  append-only;
- publish, release or deploy anything, or touch the ruleset.

### Review of batch 1 — secrets stay in, merged as `f694cb6` (PR #72), 2026-11-23

**Signed off.** Every S1 from the audit is closed, shown by the architecture
session's own reproductions against the merged binary, and the canaries are
real gates.

**CI.** Read by id from GitHub's API:
- 45169821500 on `ae375e1` (the merge result) and 45171911160 on the report,
  `4fe8935`: success on every job; `publish` and `deploy` skipped, as on every
  pull request.
- 45134071396 and 45137290142 were red on `self-check` only: the README and
  GUIDE quoted 1,753 facts and the tree had 1,754, fixed in `ae375e1`.
  Attributed; not a flake.
- `main`'s push run 45216449983 on `f694cb6`: success on every job (25;
  `deploy` skipped), `narration-parity` and `gate` included.
- **Every commit is Verified,** `14938df` to `4fe8935` and the merge
  `f694cb6`. `14938df`'s tree is exactly the review patch's.

**Verified here,** with a binary built from `f694cb6` (Go 1.27.0):
- **The six S1 reproductions,** rerun with freshly planted values: none of
  them appeared in `intent` text or JSON, `check` text or SARIF (F44-001,
  F44-002), the probe's JSON (F44-004), or the agent's audit log, outbox and
  stderr (F44-006); `check` in import mode left no `.pyc` in the project
  (F44-003).
- **The pattern** caught 12 of the review's 15 shapes. The three misses were
  the review's own malformed strings: `AIza` and `glpat-` keys of their real
  length are caught, and a password with a raw `/` is not a URL (its
  percent-encoded form is caught).
- **Three mutations of its own, each red and restored:** render's skip-reason
  redaction removed, and the agent's reason redaction removed, each turned
  `TestNoPlantedSecretLeavesAnyExit` red; `PYTHONDONTWRITEBYTECODE` dropped
  turned `TestCulpritWritesNothingIntoTheProjectItReads` red, naming both
  `.pyc` files.
- **A nit, carried:** `token_env=NAME` is redacted, though its value names a
  variable, and the fixture records it in neither `survive` nor
  `over_redacted`.

**The run's decisions, accepted:**
- The key stays and only its value goes. The YAML colon form was narrowed when
  a sweep of the repository's own strings found three of Culprit's messages
  mangled; each is now a `survive` row.
- Push protection was respected: the documented Stripe example key was
  replaced with a short fake before anything was pushed. Alert #2, the
  fixture's `AIza` row, was dismissed as used in tests, with the owner's
  approval.
- The README's fact count is CI's, since the local self-check differs in every
  figure.
- Decision 8 measured Git Bash and the order-service image; the PowerShell leg
  was refused by the session's classifier. The measurement is enough to rule
  F44-012.

**The owner's decisions,** given on 2026-11-23:
- **The legacy surfaces are retired** (F44-025 to F44-029, F44-038, F44-077):
  incidents, postmortems, RAG memory with the Python MCP server, anomaly
  detection, and the ingest gateway with Redis Streams. In batch 7, their
  code, routes and screens go; stored data stays, and no table or row is
  deleted without the owner's say. Anything the owner's own Claude Code setup
  relies on is checked first and raised if removing it would break it.
- **Confirmed field findings are private, then disclosed** (F44-019): kept in
  a private record outside the public repository; a security issue goes
  through the target project's private vulnerability reporting or its
  `SECURITY.md` contact, any other bug as a normal issue; nothing is published
  before the project has been told, and never the target's configuration
  values. The runbook says so (batch 6).

**Rulings:**
- **F44-011, what a shape claims.** A format class is lexical: it never
  depends on a number's size. Digits alone are `numeric`; `booleanish` is
  words only; a bare number is never `port`. The vocabulary does not change.
- **F44-012, the launcher's own variables.** Keyed on an OS fact, never a
  name, as Q42 ruled: the working directory joins the hostname, so a variable
  whose value is the directory the OS reports for the process is recorded
  present with its value unshaped. With F44-011, a counter such as `SHLVL`
  keeps one shape. What remains is real: a different launcher is a different
  environment. LIMITS says to launch `diagnose` and `verify` the same way, and
  the tour captures from a clean environment.
- **F44-055, observations are not configuration.** A DNS, port or TLS reading
  is an observation the capture made at one moment. Every CONFIGURED predicate
  declares which it is, where the predicate is defined; `verify` counts
  unexplained changes of configuration only, and reports an observation that
  changed as an observation. No fact changes plane: that would be a schema
  change, and LIMITS records that these observations live in the CONFIGURED
  capture.
- **F44-063, an edge that does not say.** Neither guess is right: following it
  overstates (Python), dropping it understates (Go, against its own doc). A
  component reachable from an entry point only through an edge of `unknown`
  criticality has severity `unknown`, naming that edge, in both languages,
  from one fixture.
- **Q46.** `probe.auth.propagation` takes `token_env`, as
  `probe.auth.token_shape` does, so it can be sent as a task again, under
  F44-005's rule.
- **MCP's `readOnlyHint`.** A tool that can run a manifest's command runs the
  user's code, so its hint is false; it stays true only where a tool runs
  nothing.

### Batch 2 — facts that hold (brief, 2026-11-23)

**Findings:** F44-010, -011, -012, -013, -055, -057, -058, -063, -064 and
-090, Q46, and the two carried nits. Branch `phase-44-b2`, from `origin/main`;
its first commit is this review.

**Decided:**
1. **Step 0.** Confirm `main`'s push run 45216449983 on `f694cb6` by id.
2. **Lexical format classes (F44-011).** Rows in the shared `formats` fixture
   first: `1`, `0`, `4`, `22`, `8080` and `65500` are `numeric`; `true`, `Off`
   and `yes` are `booleanish`. Before changing the rule, `git grep` every
   reader of `port` and `booleanish`; if any rule depends on them, stop and
   raise it. `docs/UPGRADING.md`: re-capture after upgrading, as for Q42.
3. **The working directory joins the identity rule (F44-012).** In the process
   adapter, the directory is injected like the hostname, a variable equal to
   it is recorded present with its value unshaped, and the capture's meta
   counts it. Nothing is keyed on a name.
   - **Test:** `verify` over two process captures from one kind of shell, at
     different depths and directories, finds no difference in `SHLVL` or
     `PWD`; the same change on a variable that is neither the directory nor a
     counter still counts.
   - **Docs:** LIMITS says the process adapter records the environment it is
     launched in, the launcher's own variables included, so `diagnose` and
     `verify` are launched the same way; the GUIDE's tour captures from a
     clean environment (`env -i` with `PATH` and `HOME`).
4. **Observations are not configuration (F44-055).** Each CONFIGURED predicate
   declares whether it is configuration or an observation, where it is
   defined, read by Go and Python from one place. `verify` counts
   configuration only; an observation that changed appears in the record as
   one, never as `changed_underneath`.
   - **Test:** a pair of captures differing only in a DNS observation is not
     `changed_underneath`; the same difference on a configuration predicate
     still is.
5. **Severity's third state (F44-063, F44-064 c).** A component reachable from
   an entry point only through an edge of `unknown` criticality gets severity
   `unknown`, naming the edge. Go's `severity` and Python's
   `upstream_connections` read one fixture under `shared/tests/`. UPGRADING
   says where findings' severities change.
6. **Honest absence.**
   - **F44-010:** the migration-head reader reads a tuple `down_revision`, a
     merge; the `c09` fixture first.
   - **F44-013:** the Kubernetes capture is never complete from a Deployment
     template alone, since the image, `envFrom` and admission webhooks add
     keys it cannot see. It says which sources it could not read, and judges
     no key missing.
   - **F44-057:** an unreadable or too-deep part of a repository is a skipped
     entry naming its path, in every extractor.
   - **F44-058:** a migration file that does not parse is named as unreadable,
     and a chain with an unreadable file yields no "not migrated" finding.
   - **F44-090:** a key that is not valid UTF-8 is named as unreadable, its
     bytes escaped, and never becomes a subject.
7. **Two readers, one value (F44-064 a, b).** The snapshot diff and
   never-render-a-value each get one fixture under `shared/tests/` that Go and
   Python both read.
8. **Q46.** `probe.auth.propagation` takes `token_env`, read in the agent's
   memory only, as `token_shape` does; its catalogue version rises, and its
   422 no longer says it cannot be sent.
9. **The nits.** `token_env=NAME` becomes an `over_redacted` row with its
   `why`. Every MCP tool that can run a manifest's command sets `readOnlyHint`
   false.

**Do NOT:**
- change a verdict rule beyond decision 4, or the shape vocabulary;
- move a fact between planes, or key anything on a list of names;
- change the fault library's expectations: if an outcome in `results.json`
  changes, stop and raise it;
- publish, release or deploy anything, or touch the ruleset.

### Review of batch 2 — facts that hold, merged as `760cdfd` (PR #73), 2026-11-24

**Signed off, subject to batch 3's step 0** attributing `main`'s red `e2e
(none)` (below), and with Q47's correction first in batch 3. The fault
library's expectations and results did not move, and every new rule is a gate
a mutation turns red.

**CI.** Read by id from GitHub's API:
- 45232041694 on `5ed4057` (the merge result) and 45234466757 on the report,
  `0f55a43`: success on every job; `publish` and `deploy` skipped, as on every
  pull request.
- 45229026168 on `6d9c8c8` was red on `kind-capture` only: it still asserted
  that a readable cluster gives no skip, the claim F44-013 withdrew. Fixed in
  `5ed4057` to expect the template's one skip and its reason. Attributed; not
  a flake.
- `main`'s push run 45425513632 on `760cdfd`: **failure.** `e2e (none)` failed
  at "Quickstart, under a pseudo-terminal", two and a half minutes into
  building the images, so `narration-parity` was skipped and `gate` failed,
  while the same tree (`0f55a43`, `eb39f47`) passed that job on 45234466757
  the day before. Every `build` job passed, and all five `publish` jobs pushed
  and attested anyway: F44-008 again. Not attributed here: job logs need a
  token. Batch 3's step 0 reads the log, reruns, and fixes it first if it is
  ambient.
- **Every commit is Verified,** `bc4e833` to `0f55a43` and the merge
  `760cdfd`. `bc4e833`'s tree is exactly the review patch's.
  `cli/testdata/faultlib/` and `demo-services/faults/` are unchanged from
  `f694cb6`.

**Verified here,** on `760cdfd` (Go 1.27.0):
- `go test` in `model`, `capture`, `verify`, `severity` and `diverge`: ok. The
  shared shape, capture-diff, request-path, verification and render tests in
  Python: 215 passed.
- **Four mutations of its own, each red and restored:** severity following an
  edge of unknown criticality as on the request path (the request-path fixture
  red); the identity rule keyed on the names `PWD` and `HOSTNAME` (the
  identity test red, as the rule must be an OS fact); `dns_resolves` declared
  configuration (three tests red, among them "an observation that changed is
  not a change underneath"); Python's `booleanish` taking `1` and `0` again
  (the `formats` fixture red).

**The run's decisions, accepted:**
- The brief's `verify` test for F44-012 was not red before the change, as the
  run said: paths are one class at any length, and F44-011 had already fixed
  `SHLVL`. The capture test holds the rule; the `verify` test holds the
  comparison. Accepted.
- An unflagged, older verification is judged as before, so stored records
  still validate; UPGRADING upgrades the control plane first. Accepted.
- Go disagreed with Python on two capture-diff cases and moved to Python's
  safe side (a one-sided key keeps its other questions; an unparseable subject
  is never printed). No verdict moved. Accepted.
- `readOnlyHint` is true for `system_model`, `check` and `explain_connection`
  only under `--no-plugins`; `probe`, `diagnose` and `verify` are never
  read-only. Accepted.

**Rulings:**
- **Q47, what an incomplete capture may still say.** Incompleteness is about
  what Culprit could not see; it must never hide what it did see. When both
  captures read a Deployment's template, a key one template lists and the
  other does not is a difference, worded as a change to the template ("no
  longer listed; it may now come from a source Culprit cannot read"), and it
  counts in `verify` and `env diff`. A key from a source neither capture read
  is never compared, and absence is still never evidence against INTENT. My
  F44-013 ruling over-reached; this corrects it. The CLI and the stored diff
  (`GET /captures/diff`) agree, from rows in `capture_diff_conformance.json`.
- **Q48, `unknown` and the gate.** A finding Culprit cannot classify must not
  pass the default gate silently, and must not be guessed as breaking either.
  For `--fail-on`, `unknown` counts as `degrades`: the default fails on it,
  `--fail-on=breaks_request_path` does not. The output says why. UPGRADING and
  LIMITS correct batch 2's note.
- **F44-014, a claim's deadline.** A claimed task not completed within its
  deadline is failed with a reason naming the claim's time and the deadline;
  it is never re-queued, since a probe may have run part-way. The deadline is
  the task kind's own timeout plus a margin, 15 minutes by default, set on the
  server. Expiry is applied when tasks are read, with an injected clock: no
  new background service. An agent that restarts fails its own unfinished
  claims instead of skipping them.
- **F44-042, sessions after a password reset.** LIMITS states the windows now;
  a token version is deferred past the field trial, whose control plane is a
  local quickstart with one user.
- **F44-043, request size.** Measure the largest body a legitimate client
  sends in the e2e and fault-library runs, and cap `/api/*` in Caddy and in
  the signed-route dependency with a margin of four times that. LIMITS names
  the number; a 413 names the limit.
- **F44-008** needs no ruleset change: `gate` stays the one required check,
  and the new publish job needs `gate` on pushes and tags only.

### Batch 3 — reliable under strain (brief, 2026-11-24)

**Findings:** Q47 and Q48 first, then F44-008, -009, -014, -015, -039, -040,
-041, -042, -043, -044, -047 and -050. Branch `phase-44-b3`, from
`origin/main`; its first commit is this review.

**Decided:**
1. **Step 0: attribute `main`'s red push run first.** Run 45425513632 on
   `760cdfd` failed `e2e (none)` at "Quickstart, under a pseudo-terminal", two
   and a half minutes into building the images, while the same tree passed
   that job on 45234466757 the day before. Read the failed log (`gh run view
   45425513632 --log-failed`), attribute the cause, then rerun the failed jobs
   (`gh run rerun 45425513632 --failed`) and record both by id.
   - **If an input outside the repository moved** (a base image, an unpinned
     package, a registry), it is ambient: fix it first in this batch, in its
     own commit, and never by weakening the job. **If it was the runner,** it
     becomes a finding with its cause (D6). **If the cause is in the code,**
     stop and raise it.
2. **Q47,** as ruled: rows in `capture_diff_conformance.json` first (a key in
   one template and not the other is a difference; a key from an unread
   `envFrom` source is not compared), read by `verify.Differences`, `env diff`
   and the stored diff. Test: two Kubernetes captures whose templates differ
   by a key are not `verified` past it. Update `kind-capture` only if its
   expectation changes, and say why.
3. **Q48,** as ruled, with the CLI's `--fail-on` tests shown red first.
4. **Publish waits for `gate` (F44-008).** Images are built and scanned as
   now, passed as artifacts, and pushed, attested and verified in a job that
   needs `gate`, on pushes to `main` and tags only. `gate` never needs it.
   `test_ci_workflow.py` asserts "publish needs gate" first. Proof: `main`'s
   push run after the merge.
5. **The quickstart over an older env file (F44-009).** Backfill every key
   `bootstrap_env.py` generates that the file lacks; never overwrite or
   regenerate a key that is there. A script test over an env file without
   `NARRATOR_DB_PASSWORD` fails first.
6. **A claim's deadline (F44-014),** as ruled, tested in `api/tests` with a
   claim and an injected clock.
7. **The API under strain.**
   - **F44-015:** trust `X-Forwarded-For` from the one Caddy hop the compose
     files declare, never from any address; the per-address limit shown per
     address.
   - **F44-041:** "planted or real, never both" becomes a constraint in a new
     migration, round-trip tested. If existing rows would violate it, the
     migration stops and says how many and what to do; it never alters or
     deletes a row.
   - **F44-043:** the measured cap, as ruled.
   - **F44-044:** one error shape, the one most routers already use, defined
     once; every router's errors pass through it; `frontend/src/lib/api.ts`
     reads that shape only; a test fails first on a route that answers in
     another.
   - **F44-047:** a unique violation on a create is a 409, tested with two
     concurrent sessions.
   - **F44-050:** CORS origins are trimmed.
8. **The worker under strain.**
   - **F44-039:** an entry Postgres refuses is quarantined with its reason, as
     LIMITS already says of poison messages, and the drain carries on.
   - **F44-040:** the drain lock is released only by its holder,
     compare-and-delete with a token, and renewed while held.
9. **F44-042:** the LIMITS entry, as ruled.

**Do NOT:**
- delete, alter or re-label a stored row, or drop anything; new migrations
  only, each round-trip tested;
- re-queue a task automatically, or add a background service;
- change the ruleset or `gate`'s needs; a tag cannot be cut to prove the tag
  path;
- change the fault library's expectations: if an outcome changes, stop and
  raise it;
- publish, release or deploy anything beyond what `main`'s push run already
  does.

### Review of batch 3 — reliable under strain, merged as `028ace7` (PR #74), 2026-11-26

**Signed off.** Q47 and Q48 hold, publishing now waits for `gate`, and the
API, the worker and the agent hold under the strains the audit found, each
held by a test a mutation turns red.

**CI.** Read by id from GitHub's API:
- 45774432693 on `736998d` (the merge result, with the cap): success on every
  job; `publish` and `deploy` skipped, as on every pull request. The pull
  request was marked ready after that run finished.
- 45454853674 and 45459301798 were red on the run's own slips, fixed and named
  in the report: a test fixture's type (`pyright`) and
  `AGENT_TASK_DEADLINE_MINUTES` missing from `api/.env.example`, which
  Culprit's self-check of this repository found.
- `main`'s push run 45800399101 on `028ace7`: success on every job (25;
  `deploy` and the two stages' skipped halves skipped), `narration-parity` and
  `gate` included. **F44-008's proof:** `gate` finished at 10:31:59 and all
  five `publish` jobs started at 10:32:01 to 10:32:02, each loading the image
  `build` scanned and passing the ref guard and the tightened verify;
  `build`'s own publish stage was skipped.
- **Step 0.** 45425513632's red `e2e (none)` was `sum.golang.org` answering an
  HTTP/2 `INTERNAL_ERROR` while `xcaddy` verified Caddy's modules; attempt 2
  is green on every job. Attributed to the build's network, not the code:
  F44-093, ruled below.
- **Every commit is Verified** by GitHub's API, and `b405ffb`'s tree is
  exactly the review patch's.

**Verified here,** on `028ace7` (Go 1.27.0):
- `go test` in `model`, `diverge`, `verify`, `check`, `transport` and
  `cmd/culprit`: ok (`check` after `npm ci` in `extractors/node`, as CI does).
  `test_ci_workflow.py`: 70 passed. `api/tests/test_body_limits.py`: 13
  passed.
- **Six mutations of its own, each red and restored:**
  - Q48: `unknown` no longer counted as `degrades` (`TestFailOnThreshold` and
    the gate's message test red);
  - Q47: a template's key treated as from a source no capture read (the
    template-change tests in `diverge` and `verify` red);
  - Q49: the agent's batches sized at the whole cap (the 500-entry backlog and
    readings tests red);
  - Q49: `agents/me/audit` dropped from the class table ("every route is
    classified" and "the bulk routes are the ruling's" red);
  - F44-008: `publish` needing `build` rather than `gate` ("publish needs
    gate" red).

**The run's decisions, accepted:**
- Q47 keys only: a renamed, dropped or emptied `envFrom` source is not
  compared, as LIMITS says.
- F44-014: no task kind has its own timeout, so the deadline is the margin, 15
  minutes; a late result is kept and the task stays failed.
- F44-041's constraint uses `btree_gist`. Carried to batch 4: show what the
  migration says under a role that cannot create the extension.
- Q49: a route in no class is held to the small cap; an investigation or
  verification over the cap is refused before it is sent, since one document
  cannot be split; Caddy's own 413 is answered in the API's error shape.

**Q49, ruled mid-run on 2026-11-26** (the full text is `q49-ruling.md` in the
owner's outer folder). It amends F44-043's ruling, which was wrong: four times
CI's largest body would have refused an INTENT bundle, a capture envelope and
an agent's backlog, none of which CI sends. A measurement of CI is not the
distribution of real traffic.
- One cap per kind of route, declared in one table: bulk, 16 MiB
  (`CULPRIT_MAX_BULK_BODY_BYTES`), for bundles and batches; small, 64 KiB, for
  everything else; a route the table does not name fails a test.
- Caddy's `max_size` equals the bulk cap, held by a test that reads both; a
  413 names the limit and the setting; the agent batches by bytes under half
  the cap and never retries a 413 unchanged.

**Rulings for batch 4:**
- **F44-007, a flake with a working guard.** Accepted as a first occurrence,
  and made attributable next time: on that failure the step prints what would
  explain it. Never a retry.
- **F44-093, the checksum database.** The Caddy build stops reaching
  `sum.golang.org`: its module graph is committed (a `go.mod` and `go.sum` for
  the Caddy build, generated once by `xcaddy` and kept in the repository),
  built with `-mod=readonly`, so a missing sum fails rather than reaches out.
  Dependabot keeps it current. The module proxy is still needed, and LIMITS
  says so; vendoring the graph is not worth its size.

### Batch 4 — gates that are gates (brief, 2026-11-26)

**Findings:** F44-007, -024, -045, -065, -089 and -093, and the `btree_gist`
check carried from batch 3. F44-082 closed in batch 1, with render's first
tests; confirm it with `go test -cover`. Branch `phase-44-b4`, from
`origin/main`; its first commit is this review.

**Decided:**
1. **Step 0.** Confirm `main`'s push run 45800399101 on `028ace7` by id, its
   new `publish` job started after `gate`.
2. **The isolation walk's two survivors (F44-024).** A walk test where a
   passing component has an open hypothesis below it: it must be ruled out,
   citing the reading. Show ISO1 and ISO2, the audit's two surviving
   mutations, red.
3. **Paths around the boundaries (F44-045),** each made a failing case first:
   - the network allowlist checks `cmd/culprit` as well as `internal/...`;
   - an error from `go list` fails the check instead of skipping it;
   - the worker's provider contract covers `urllib`, `http.client`,
     `voyageai`, `google` and `app.main`.
4. **Gates shown red (F44-065).** A mutation test each for
   `check_schema_drift.py`, `check_migration_round_trip.py`,
   `check_agent_image.sh` and `fast_gates.sh`.
5. **The security-doc checker (F44-089)** holds every claim row in
   `SECURITY.md`'s threat table, not only "cannot", and fails when a named
   test is skipped or marked to fail. A claim without a test fails it first.
6. **F44-007's diagnostics.** On the agent-image guard's failure, the step
   prints `kind version`, the node's `ctr -n k8s.io images ls`, the archive's
   `index.json` and the import's own output. The mutation: delete the import,
   and the guard fires with all four printed.
7. **F44-093, as ruled.** `frontend/Dockerfile` builds Caddy from the
   committed module graph with `-mod=readonly`; `.github/dependabot.yml`
   covers that directory; LIMITS says the module proxy is still needed. Go
   asks the checksum database only for a module missing from `go.sum`, so the
   proof is the build succeeding read-only, and its mutation: delete one line
   of the committed `go.sum`, and the build fails at once with a missing-entry
   error instead of fetching it.
8. **The `btree_gist` check.** Run migration `d1e5b9c3a7f2` under a role that
   cannot create the extension, and record what it says. If it is not a clear
   message naming the extension and what to do, make it one, test first.

**Do NOT:**
- weaken a gate to make its mutation test pass, or mark a test skipped or to
  fail;
- change the Caddy version, its plugins, or any action's version;
- change the fault library's expectations: if an outcome changes, stop and
  raise it;
- publish, release or deploy anything beyond what `main`'s push run already
  does, or touch the ruleset.

### Review of batch 4 — gates that are gates, merged as `d88008d` (PR #80), 2026-12-07

**Signed off.** Each gate the audit found hollow now fails when what it guards
breaks: the walk's two survivors, the paths around the boundaries, four gates
with no red test, the security-doc checker, and the Caddy build, which no
longer asks `sum.golang.org`. Two smaller gaps of the same kind were found
here and go to batch 5 (F44-094, F44-095).

**CI.** Read by id from GitHub's API:
- 47825745104 on `a0bdbc5` (the merge result) and 47828621932 on `3d11e76`
  (the report): success on every job; `publish` and `deploy` skipped, as on
  every pull request. The fault library's results are unchanged in all four
  shards.
- `main`'s push run 47848080121 on `d88008d`: success on every job (28;
  `deploy` and the two stages' skipped halves skipped), `narration-parity` and
  `gate` included. `gate` finished at 17:15:06 and all five `publish` jobs
  started at 17:15:09, after it; the frontend image was built from the
  committed module graph.
- **Step 0** read 45800399101 by id: `gate` finished at 10:31:59 and every
  `publish` job started at 10:32:01 or later. F44-008 holds.
- **Every commit is Verified** by GitHub's API (13 of 13), and `103c374`'s
  tree is exactly the review patch's.
- Dependabot opened #81 (Caddy 2.11.7 to 2.11.9 in `frontend/caddy`) within a
  minute of the merge: F44-093's update path works.

**Verified here,** on `d88008d` (Go 1.27.0):
- The eight new script test files: 115 passed. `go test ./internal/isolate/`:
  ok. `go test -cover ./internal/render/`: 51.4%, so F44-082 is closed.
  `lint-imports`: 8 kept. The security-doc checker: 48 claim rows, 87
  references, none skipped.
- The network allowlist test failed here at first, because `go list` could not
  reach `go.yaml.in`. Before F44-045 it would have skipped and passed. It
  passed once that module came from GitHub.
- The precondition in `d1e5b9c3a7f2` was run on a real Postgres 16: for a role
  without CREATE on the database it answers no, and Postgres refuses `CREATE
  EXTENSION btree_gist`; for the database's owner it answers yes, and the
  extension is created. It predicts Postgres exactly.
- **Mutations of its own, each restored:**
  - red: ISO1 and ISO2 again, and ISO3, a pass that rules out without citing
    the reading;
  - red: a Go test the threat model names marked `t.Skip`, and a Python one
    marked `skipif`;
  - red: `from http import client` in `app.anomaly`; a package under
    `internal/` that does not load;
  - red: the Caddy build without `-mod=readonly`, and without `go.sum` copied
    in;
  - **survived:** `import voyageai` in `app.narrate`, because "only RAG
    reaches Voyage" does not list the narrator (F44-094);
  - **survived:** `import _ "net/rpc"` in `cmd/culprit`, because a command's
    own imports are checked against three exact names, and `net/rpc` links
    `net` (F44-095).
- Not reproduced here: the build failing at once on a missing `go.sum` line,
  since this workspace cannot download Caddy's modules at all. The run's
  logged mutation and CI's read-only build stand for it.

**The run's decisions, accepted:**
- The self-check counts the committed Caddy modules as the dashboard's
  dependencies (164 subjects, unverifiable). That is true of the image, so it
  stays, and the README's figures are CI's.
- Phase 43's Dependabot test amended to the F44-093 ruling: still exact, the
  two entries and nothing else.
- `SECURITY.md`'s two rows: one claim now names its four tests, and one limit
  became a paragraph.
- F44-007's diagnostics stay UNTESTED against a real cluster until the guard
  next fires. Each of the four is tested with stubs.

**Q50, ruled: the edit to `d1e5b9c3a7f2` stands.** The rule against editing an
applied migration exists so that a database's recorded revision always means
the same schema. This edit changes no statement on any path where the
migration succeeded. It adds one read-only query before the first change, and
it turns a traceback into a message on the path where the migration already
failed and changed nothing.
- No new migration could do it, because the failure is inside this one, before
  any later migration runs. A general check in `env.py` would run before every
  migration for one migration's need.
- §2's rule now carries the exception, and only this exception: a check added
  before a migration's first change, which only stops it with a clearer
  message, leaving every path on which it succeeded unchanged. The round trip
  stays tested in CI.

**Findings placed (none had a batch):** all four go to batch 6, with the
first-run and quickstart work. Ruled now, so batch 6's brief only carries
them:
- **F44-085:** `infra/docker-compose.yml` publishes every port on 127.0.0.1
  only.
- **F44-086:** the API refuses to start with a `JWT_SECRET_KEY` shorter than
  32 bytes. HS256 requires a key of at least 256 bits (RFC 7518, section 3.2).
  That refuses `api/.env.example`'s placeholder by its length, never by a list
  of names. CI's own keys are checked against it first.
- **F44-088:** the frontend image runs Caddy as a user other than root,
  keeping port 80 through a file capability set in the build stage (`setcap`
  there only, approved), so no published port moves.
- **F44-092:** the password line stays. Q41 decided it: the quickstart shows
  it at the end, locally only, and under CI it names the file instead.
  F44-070's "what is safe to attach to a bug report" names that line.
  `curlimages/curl` is pinned by digest, where Dependabot can keep it current
  if such a place exists; otherwise LIMITS says it is updated by hand.

**Rulings for batch 5:**
- **F44-035 and F44-018, one convention for exit codes.** 0: it ran, and the
  result is clean. 1: it ran, and the result is one a pipeline should stop on.
  2: it could not run. 3: it ran, but nothing was checked. A check that
  compared nothing is not clean, and saying so is criterion 2 of §1. No
  release has been cut, so changing a code now costs one line in UPGRADING.
- **F44-075, half withdrawn.** The answer is sent twice because the MCP
  specification asks a tool that returns structured content to also return it
  as serialized JSON text, for older clients, and some clients pass only the
  text to the model. That stays. The bound is the real defect. It is set from
  the clients' documented limits, not from a measurement of ours: Claude Code
  warns over 10,000 tokens and saves text over 50,000 characters to a file.

### Batch 5 — the interface (brief, 2026-12-07)

**Findings:** F44-018, -032, -033, -034, -035, -073, -074, -075, -076 and
-091; the dashboard's screens, which part 1 could not render (§4.7); F44-094
and F44-095, found by the review of batch 4. Branch `phase-44-b5`, from
`origin/main`; its first commit is this review.

**Decided:**
1. **Step 0.** Confirm `main`'s push run 47848080121 on `d88008d` by id. If it
   is red anywhere, attribute it before anything else. Then the Dependabot
   pull requests open when the branch is cut (#76, #77, #78, #79 and #81 on
   2026-12-07): merge each branch into this one, one at a time, signed,
   running the suites it touches. Push and run `/ci` before decision 2, so
   that a red run belongs to the bumps. A bump that turns anything red is left
   out and raised, not fixed. When this pull request merges, GitHub closes
   them as merged.
2. **The screens.** A job that runs only when started by hand renders every
   route in `frontend/src/routes/` at 390, 768 and 1440 pixels wide. It covers
   the populated, empty and error states, and loading and overflowing where
   the e2e stub can produce them (otherwise UNTESTED, with the reason). It
   signs in with the e2e stack's own generated admin, never local credentials,
   and uploads the screenshots as an artifact.
   - Before starting it, show from the workflow that a hand-started run cannot
     reach `publish` or `deploy`. If that cannot be shown, stop.
   - Look at every screenshot against §4.7's list. Record each defect as a
     finding from F44-096, labelled, with the screenshot's name. Name the
     artifact's run id in the report.
   - **Change nothing in the dashboard in this batch.** The review and the
     owner judge the screenshots first.
3. **Two gaps from the review (F44-094, F44-095),** each a failing case first:
   - "only RAG reaches Voyage" holds `app.narrate` too. The failing case:
     `import voyageai` in `app.narrate`, which the current contract keeps.
   - a command's own imports are held by what they link, not by name: a
     standard-library package a command imports fails when its own
     dependencies include `net`, `net/http` or `crypto/tls`. The failing case:
     `import _ "net/rpc"` in `cmd/culprit`, which the current test passes. No
     list of names.
4. **Exit codes (F44-035, F44-018),** as ruled: 0 clean, 1 a result a pipeline
   should stop on, 2 could not run, 3 nothing checked.
   - First tabulate every command's codes today, from the code, in the report.
   - 1 covers findings at or above `--fail-on`, a partial diagnosis, and a
     verification other than `verified`. 3 covers a comparison of zero facts
     and a capture that saw nothing, with a message saying why.
   - One table in the code. Every command's help states its codes from it,
     held by a test over every command. UPGRADING lists every code that
     changed.
   - If a command does not fit the convention, stop and raise it.
5. **Help (F44-032, -033, -073).**
   - The root help names every command and what it is for, and no plan
     document. `culprit version` prints what `--version` prints.
   - No flag's usage holds a backtick, held by a test over every flag of every
     command. Its mutation: restore one.
   - Every command a user runs has an example, held by a test over every
     command that is not hidden. `probe`'s target list names `http:` subjects.
6. **`probe -f` (F44-034)** finds `culprit.yaml` as every other command does,
   through the same function. Test first.
7. **Where errors send people (F44-074).**
   - `docs/MANIFEST.md` is the `culprit.yaml` reference: every key of the
     manifest schema both readers share (Q28). A test fails on a schema key it
     does not mention.
   - An error that sends a user somewhere names a user's document (the
     reference, the GUIDE, INSTALL, LIMITS) by its URL on GitHub, never a plan
     document, a phase, a ruling number or a path inside the repository. A
     test over `cmd/culprit`'s non-test string literals fails on a plan
     document's name or a ruling number. Its mutation: add one.
   - LIMITS says the links point at `main`'s documents, so an older binary may
     see newer text.
8. **MCP (F44-075, -076),** as ruled.
   - Both copies stay. Each answer is bounded at 40,000 bytes of serialized
     JSON by default, set by `culprit mcp --max-answer-bytes`.
   - Over the bound, an answer carries whole items only, never a cut one, with
     `truncated: true`, how many were shown and left out, and how to narrow
     the request. If a tool has no way to narrow, the notice says so; adding
     an argument is a question. Tests at the bound and one item past it.
   - The GUIDE says what answers carry: facts in structured fields, and fixed
     sentences written in the code; no model's text. Name the test that holds
     that, or write one.
9. **`verify` with no readings (F44-091)** says there was nothing to
   re-measure, because the investigation recorded no readings, and what to do:
   run `diagnose` again where its probes can reach the system. Exit 2 under
   decision 4. Test first.

**Do NOT:**
- change the dashboard, its look, or anything visual: the screens are evidence
  for the review;
- change a verdict, what counts as evidence, or any output a pipeline parses,
  except the exit codes under decision 4;
- change a dependency beyond the Dependabot pull requests in step 0;
- weaken a gate to make its mutation test pass, or mark a test skipped or to
  fail;
- change the fault library's expectations: if an outcome changes, stop and
  raise it;
- publish, release or deploy anything beyond what `main`'s push run already
  does, or touch the ruleset.

### Review of batch 5 — the interface, merged as `6648538` (PR #89), 2026-12-07

**Signed off, subject to step 0 of batch 6a.** Every command now says what its
exit code means, and a check that compared nothing no longer reports itself
clean. The help, the errors and MCP answers are fit for someone who has only
the binary, and the dashboard has been seen for the first time. `main`'s push
run did not start, for a reason outside the repository (below), so the code on
`main` has not yet run there.

**CI.** Read by id from GitHub's API:
- 47875088877 on `30c942b` (the merge result) and 47878494110 on `891f3dc`
  (the report): success on every job; `screens`, `publish` and `deploy`
  skipped, as on every pull request. The fault library's results are unchanged
  in all four shards (run 47860603935).
- **`main`'s push run 47899982749 on `6648538` ended in `startup_failure`:**
  no job ran, so nothing was tested or published. Attributed to GitHub, not
  the code. GitHub's own dependency-graph workflow, which is not in this
  repository, failed to start on the same commit in the same minutes
  (47899816477). CodeQL and two more queued for minutes, and the repository
  had never had a startup failure before. The workflow file is the one both
  pull-request runs started and passed with. A run that never started cannot
  be rerun, so batch 6a's step 0 starts one by hand.
- **Every commit is Verified** by GitHub's API (35 of 35), and `5b6cbc4`'s
  tree is exactly the review patch's.
- **Dependabot.** #77 was closed by Dependabot itself 90 seconds after batch 4
  merged, superseded by #82. Step 0 took #76, #78, #79 and #82 to #88, which
  were open when the branch was cut, and left #81 out (Q51).

**Verified here,** on `6648538` (Go 1.27.0):
- `go test` in `cmd/culprit`, `mcp`, `docs`, `extract` and `isolate`: ok.
  `lint-imports`: "only RAG reaches Voyage" is now broken by `voyageai` in
  `app.narrate` (F44-094 closed).
- **Mutations of its own, each restored:**
  - red: `check` and `env diff` reporting exit 0 when nothing was compared;
  - red: `net/http/httputil`, not the run's `net/rpc`, imported by
    `cmd/culprit` (F44-095 closed);
  - red: a plan document's name in an error under `internal/capture`;
  - red: a backtick in `probe --format`'s usage;
  - **survived:** the MCP bound letting an answer one byte over it through,
    and up to 200 bytes; 1,000 turned a test red (F44-129).
- **The screens.** At 390 px the investigation's panels spread to about 790
  px; incidents says "there are none" beside its own loading skeletons;
  investigations says no agent is paired when the call failed; a missing
  postmortem offers a Try again that cannot help. The identity holds in every
  one.

**The run's decisions, accepted:**
- **The screens harness corrected in the open:** red on 24 states first, then
  each state from a fresh page load. The "never drawn" rule was narrowed once
  after a run, and the narrowed rule still fails the red run's 24. It is this
  batch's rule, not an inherited gate.
- The literals test covers `internal/` as well as `cmd/culprit`: wider than
  the brief, and right, since `internal/` builds messages the same user reads.
- A cut MCP answer drops whole items from the end of the largest list first.
  LIMITS says the cut is by position, not meaning.
- The incident routes are UNTESTED (no incident in the e2e stack). Batch 7
  retires them.

**Rulings:**
- **Q51: take Caddy 2.11.9.** F44-093's ruling said Dependabot keeps the graph
  current. The test that pins `v2.11.7` stops that, so it is too strict. It
  holds the graph's shape instead: Caddy plus the ruled plugins, built
  read-only, its version whatever `go.mod` says and `go.sum` agrees with.
  `replace` lines exist to raise a version above what the graph would choose:
  go-jose's goes, because Caddy 2.11.9 asks for v4.1.6 itself; x/net's stays.
  Batch 6a's step 0 takes #81 with that test change.
- **Q52: no new arguments now.** The notice names `--max-answer-bytes`, which
  is enough until a real project shows a tool's answer cut. Parked until the
  field trial gives evidence.
- **Q53: an invariant names one subject.** The comment is the intent. An
  invariant becomes an INTENT fact whose subject is the pattern's literal
  text, which no subject equals, so `http:orders-api/*` is accepted and then
  checks nothing. That is a silent "clean", which §1's criterion 2 forbids.
  Refused when the manifest is read, with a message saying so. Batch 6a.

**The batches from here.** Batch 6 held about 25 findings, too many for one
run. It is split, and the dashboard gets a batch of its own:
- **6a, a safe first run:** the code and configuration a newcomer's first run
  depends on (below).
- **6b, documentation and the runbook:** F44-019 (the runbook and a private
  record of a confirmed finding, as decided on 2026-11-23), -030, -031, -037,
  -046, -067, -068, -070, -078, -079 (with `render_captures.py` accepting exit
  3), -080 and -081. Briefed at 6a's review.
- **7, legacy retirement,** unchanged. Its run lists which screen findings
  close because their screen is retired.
- **8, the dashboard's defects,** on the screens that stay. Those not closed
  by batch 7, from F44-096 to F44-128, ruled at batch 7's review. Every change
  is shown in before-and-after screenshots that the owner approves before it
  merges. No change to the identity.

### Batch 6a — a safe first run (brief, 2026-12-07)

**Findings:** F44-016, -017, -069, -071, -072, -085, -086, -088, -092 and
-129; Q51 and Q53; F44-099's stale seeds. Branch `phase-44-b6a`, from
`origin/main`; its first commit is this review.

**Decided:**
1. **Step 0.** `main`'s push run on `6648538` never started (above). Start
   CI/CD on `main` by hand, with `deploy` and `screens` left unticked. Read it
   by id: every job green, `publish` and `deploy` skipped. If it is red
   anywhere, attribute it before anything else.
   - Then the Dependabot pull requests open when the branch is cut, as in
     batch 5: merged one at a time, signed, with the suites each touches. That
     includes #81 under Q51, with the pin test changed as ruled and go-jose's
     `replace` removed, the read-only build shown passing.
   - Push and run `/ci` before decision 2.
2. **Q53.** An invariant whose subject ends in `*` is refused when the
   manifest is read, with a message saying an invariant names one subject.
   `docs/MANIFEST.md` says so. Test first.
3. **The MCP bound to the byte (F44-129).** A test over a range of bounds,
   from just above the smallest answer to past the whole one, holds every
   answer at or under its bound. The failing case: `over <= 1` at
   `bound.go:106`, which every test passes today.
4. **Windows (F44-016),** as the audit proposed. `cli-build` names its output
   with `go env GOEXE`, held by a test of the recipe. INSTALL states Git Bash
   as a Windows prerequisite.
5. **Backup and restore (F44-017, -072).** A CI job backs up the
   migration-round-trip database with the documented command, restores it into
   a fresh one, and compares every table's rows. It runs red first, on today's
   instructions. Then the commands and UPGRADING's table list are corrected,
   and INSTALL's upgrade takes a backup first.
6. **Versions (F44-069).** `culprit --version` reports the commit it was built
   from and whether the tree was clean, from Go's build information. The API
   reports its version and commit in `/health`, or wherever it already reports
   a version. Test first.
7. **Logs (F44-071).** Every service in the compose files has bounded logs (a
   size and a file count), held by a test over every service in every compose
   file. LIMITS says what the control plane logs, and where.
8. **F44-085, -086, -088, -092,** as ruled in the review of batch 4:
   - development ports published on 127.0.0.1 only, held by a test over every
     published port;
   - the API refuses a `JWT_SECRET_KEY` shorter than 32 bytes, with CI's own
     keys checked first;
   - Caddy runs as a user other than root, keeping port 80 by a file
     capability set in the build stage, held by a test of the final stage and
     shown serving in e2e;
   - `curlimages/curl` pinned by digest; the password line stays (Q41).
   - Each is shown red first.
9. **F44-099.** The e2e seeds' stale sentence is replaced by what today's walk
   writes, so the screens show the product as it is. Test data only.

**Do NOT:**
- change the dashboard's code or look: batch 8 does that, with the owner;
- change a verdict, what counts as evidence, or an exit code;
- change a dependency beyond the Dependabot pull requests in step 0;
- weaken a gate to make its mutation test pass, or mark a test skipped or to
  fail;
- change the fault library's expectations: if an outcome changes, stop and
  raise it;
- publish, release or deploy anything beyond what `main`'s push run already
  does, or touch the ruleset. The hand-started run in step 0 leaves `deploy`
  unticked.

### Review of batch 6a — a safe first run, merged as `9f91380` (PR #90), 2026-12-08

**Signed off.** A newcomer's first run is safer: development ports stay on the
machine, a weak signing key stops the API, Caddy no longer runs as root, logs
are bounded, and the version says which commit it is. The documented restore
used to lose 9 of 34 tables; now CI proves every row and grant comes back.
Batch 5's condition is met: `main` ran green before anything else.

**CI.** Read by id from GitHub's API:
- **Step 0:** 47916850353, CI/CD started by hand on `main` at `6648538`:
  success on every job; `screens`, `publish` and `deploy` skipped. Batch 5's
  sign-off is no longer conditional.
- 48017119422 on `abf1c9a` (the merge result) and 48019340754 on `a37cf37`
  (the report): success on every job, `backup-restore` included; the fault
  library unchanged in all four shards; no alert open.
- **`main`'s push run 48021448989 on `9f91380`:** success on every job (30).
  `gate` finished at 10:49:37 and every `publish` job started at 10:49:39 or
  10:49:40.
- **Every commit is Verified** by GitHub's API (17 of 17), and `6418485`'s
  tree is exactly the review patch's. #81 merged under Q51; no pull request is
  open.

**Verified here,** on `9f91380`:
- `go test` in `mcp` and `extract`: ok. `test_jwt_secret_length.py`: 4 passed.
- **Mutations of its own, each restored:**
  - red: the bound cutting an answer that is exactly at it (the sweep hangs,
    then fails); the bound letting 2 bytes over through; only `**` refused as
    an invariant's subject;
  - red: the JWT minimum at 31; `USER caddy` removed; Redis published on every
    interface; one service's logging removed; `cli-build` without `GOEXE`;
  - **survived:** the JWT rule counting characters instead of bytes (F44-130).

**The run's decisions, accepted:**
- The e2e steps ask Caddy at `localhost`, its site address, and `GET /` must
  return the dashboard's page. Asking at 127.0.0.1 got an empty 200 that
  proved nothing; found and fixed in the open.
- go-jose's `replace` removed, x/net's kept, and a test that every `replace`
  raises a version the graph would choose.
- The quickstart's frontend stays on every interface, because the agent's
  containers reach it through the bridge; the exception and its reason are
  named in the test.
- UNTESTED and carried to §7's Windows walkthrough: launching from PowerShell,
  and the `chown` UPGRADING gives for an old root-owned Caddy volume.
- RISK, in LIMITS: a runtime that drops `cap_net_bind_service` leaves Caddy
  unable to bind 80 and 443; a long but guessable key passes a length rule;
  the curl pin goes stale unseen.

**Rulings:**
- **Q54: deploy ships the scripts.** The documented backup must be on the host
  it backs up. Deploy copies `scripts/backup.sh` and `scripts/restore.sh` with
  the compose files, held by a test of what it copies. Deploy stays paused;
  batch 6b changes the job and never runs it.
- **Q55: the commit goes behind a sign-in.** `GET /health` answers status
  only, for anyone and for the compose health checks. The version and commit
  move to a route that needs a signed-in user, and the e2e step reads them
  signed in. The CLI's `--version` is unchanged. A public commit tells anyone
  which advisories apply to a running server, and it helps no one who isn't
  signed in.
- **Q56: the exclusion is right.** The compose files under `cli/testdata/` are
  inputs Culprit reads, not stacks anyone runs; adding logging would change
  what the fixtures test. It stays named in the test, with its reason, as a
  directory rather than two file names.

**F44-037 corrected here,** in §4.1's command list and its CLI loop: there is
no top-level `init`, `capture` or `pair`; they are `agent init`, `env capture`
and `agent pair`.

### Batch 6b — documentation and the runbook (brief, 2026-12-08)

**Findings:** F44-019, -030, -031, -046, -067, -068, -070, -078, -079, -080,
-081 and -130; Q54 and Q55. Branch `phase-44-b6b`, from `origin/main`; its
first commit is this review.

**Decided:**
1. **Step 0.** Confirm `main`'s push run 48021448989 on `9f91380` by id. Then
   any Dependabot pull request open when the branch is cut, as before. `/ci`
   before decision 2.
2. **The field-trial runbook (F44-019)** is a file of its own,
   `docs/FIELD_TRIAL.md`, from the audit's draft
   (`../audit-44/notes/4.7-4.9-docs-cli-tests.md`) and F44-019's list.
   - It covers: development and CI mode only; `--no-import`; every output and
     state directory outside the target; the clone pinned to a commit; `git
     status` clean after every step.
   - It says how a finding is confirmed and what its record holds: the
     subject, both sources with their lines, both commits, confirmed or false
     positive, and why. It gives that record as a template.
   - **The records themselves are kept outside the public repository,** and
     disclosure follows the owner's decision of 2026-11-23: private first, the
     target's own security contact for a security issue, nothing published
     before the project is told, and never the target's configuration values.
   - A CI test runs the runbook's own commands, as written, against
     `cli/testdata/fixtures/third-party/flask-tutorial/` and fails if they
     write anything into it.
3. **The documented paths run in CI (F44-081, -030, -067, -078).**
   - INSTALL leads a newcomer through the diagnostic journey: `check`, `env
     capture`, `probe`, `diagnose`, `verify`. The telemetry onboarding moves
     out of the first path (F44-030).
   - The GUIDE's tour keeps its state directory outside the project (F44-067),
     and its traps are fixed (F44-078).
   - A CI job runs INSTALL's and the GUIDE's command blocks as written, as
     `backup-restore` runs UPGRADING's. It is shown red first on today's text.
4. **What a user needs to know (F44-031, -046, -068, -070).** The README's
   Status is today's. LIMITS no longer says the agent has no transport. A
   section says what Culprit leaves on a machine (state directory, volumes,
   images, `infra/.env.prod` with the admin password) and how to remove each.
   A section says what is safe to attach to a bug report, naming the
   quickstart's password line.
5. **README captures (F44-079).** CI renders the captures and compares them
   with the committed ones. `render_captures.py` accepts exit 3 where the
   capture expects it. If a capture is not byte-stable from run to run, stop
   and raise it.
6. **`just --list` (F44-080).** Every recipe a user runs has a one-line
   summary that `just --list` shows, held by a test over every recipe.
7. **Q54 and Q55,** as ruled. Each is shown red first: a test of what deploy
   copies, and `/health` giving the commit without a sign-in.
8. **F44-130.** The JWT rule counts UTF-8 bytes, held by a test with a key of
   16 two-byte characters (32 bytes, accepted) and one of 31 bytes (refused).
   The failing case: the rule counting characters.

**Do NOT:**
- change the dashboard's code or look: batch 8 does that, with the owner;
- change a verdict, what counts as evidence, or an exit code;
- run the deploy job, or change anything on the VM: Q54 changes the job only;
- change a dependency beyond the Dependabot pull requests in step 0;
- weaken a gate to make its mutation test pass, or mark a test skipped or to
  fail;
- change the fault library's expectations: if an outcome changes, stop and
  raise it;
- publish, release or deploy anything beyond what `main`'s push run already
  does, or touch the ruleset.

### Review of batch 6b, first part — merged as `8b4eb8f` (PR #91), 2026-12-08

**Decisions 2 to 4 signed off; decisions 5 to 8 not done.** The run stopped at
decision 5 on Q57, as the brief told it to, and left the pull request a draft.
It was then marked ready and merged. Nothing unfinished merged: each commit is
a complete decision, and CI was green on the report's commit. What remains is
briefed below as "Batch 6b, continued".

**CI.** Read by id from GitHub's API:
- 48024288833 on `20af27b` (step 0's `/ci`) and 48044762004 on `39f3d32` (the
  report): success on every job, `field-trial` and `documented-paths`
  included; the fault library unchanged.
- `main`'s push run 48051580007 on `8b4eb8f`: read by batch 6b continued's
  step 0.
- **Every commit is Verified** by GitHub's API (7 of 7), and `20af27b`'s tree
  is exactly the review patch's.
- The run's correction is accepted: of 48021448989's 30 jobs, 26 succeeded and
  4 were skipped by design. "Success on every job" in these reviews means no
  job failed.

**Verified here,** on `8b4eb8f`:
- `check_field_trial.py`: the runbook ran as written and left the target
  unchanged.
- **Mutations of its own, each restored:**
  - red: one quickstart volume dropped from the GUIDE's removal table;
  - **survived, harmlessly:** the runbook's state directory moved inside the
    target. The runbook runs only `intent` and `check`, which never touch the
    state directory, so nothing is written and the property the check holds is
    still true. When the runbook gains a command that uses the state
    directory, this mutation must turn it red.

**The run's decisions, accepted:**
- The trial check also holds `--no-import` directly, because a write-only
  check let `--app` through on a fixture whose import fails before it writes.
- The documented-paths harness lets `culprit` exit 1 or 3 and fails on
  anything else; it found two races and a redirect trap in the GUIDE that no
  reader had hit.
- RISK, accepted: `documented-paths` takes about five minutes; the trial check
  reads `--no-import` from the Python extractor only; the GUIDE's removal
  table is held to volumes only.

**Rulings:**
- **Q57: the probe capture serves on a fixed port,** 8765, the tour's. The
  image stays exactly what ran, and a busy port fails the render, saying so.
  Rewriting the port would draw part of the README by hand, which Phase 31's
  rule forbids, and masking it in CI would leave a committed image no run
  reproduces.
- **F44-131: an absolute root is refused** when the manifest is read, with a
  message saying a root is relative to `culprit.yaml`. That matches
  MANIFEST.md, and it is the smaller change: honouring an absolute root would
  let a manifest point extraction anywhere on the machine.
- **For LIMITS:** an extractor's `command` expands no variable itself; it is
  run as written.

**A note for the owner, not the run.** When Claude Code stops on a question,
send its stop to the architecture session instead of merging. The question
gets ruled, and the run finishes the batch in one pull request.

### Batch 6b, continued (brief, 2026-12-08)

**Findings:** F44-079, -080, -130 and -131; Q54, Q55 and Q57. These are
decisions 5 to 8 of the brief above, with Q57 ruled, and F44-131. Branch
`phase-44-b6b-2`, from `origin/main`; its first commit is this review.

**Decided:**
1. **Step 0.** Confirm `main`'s push run 48051580007 on `8b4eb8f` by id. Then
   any Dependabot pull request open when the branch is cut. `/ci` before
   decision 2.
2. **README captures (F44-079),** as decision 5 above, with Q57:
   `render_captures.py` serves the probe capture on port 8765, and a busy port
   fails the render, saying so. CI renders the three captures and compares
   them with the committed ones, byte for byte. `render_captures.py` accepts
   exit 3 where a capture expects it. Red first: today's port 0.
3. **`just --list` (F44-080),** as decision 6 above.
4. **Q54 and Q55,** as decision 7 above.
5. **F44-130,** as decision 8 above.
6. **F44-131.** An absolute `extract.components{}.root` is refused when the
   manifest is read, with a message, in both readers if Python reads it too
   (one shared fixture). Test first. LIMITS also says an extractor's `command`
   expands no variable.

**Do NOT:**
- change the dashboard's code or look: batch 8 does that, with the owner;
- change a verdict, what counts as evidence, or an exit code;
- run the deploy job, or change anything on the VM;
- change a dependency beyond the Dependabot pull requests in step 0;
- weaken a gate to make its mutation test pass, or mark a test skipped or to
  fail;
- change the fault library's expectations: if an outcome changes, stop and
  raise it;
- publish, release or deploy anything beyond what `main`'s push run already
  does, or touch the ruleset.

### Review of batch 6b, continued — merged as `ff04a97` (PR #92), 2026-12-10

**Signed off.** The README's three captures are now held by CI byte for byte,
every recipe says what it does, deploy carries the backup scripts, `/health`
no longer tells anyone which commit runs, and two small rules (bytes, absolute
roots) are held by tests. Batch 6, documentation and the first run, is
complete.

**CI.** Read by id from GitHub's API:
- 48289728759 on `f0d65cd` (the merge result): no job failed; the fault
  library unchanged in all four shards; no alert open.
- **Run 48070977669, attempt 1,** had two red jobs on the report's first
  commit. Each is now a finding: F44-132 (the fault library) and F44-133 (the
  login limit). The rerun that followed was diagnosis, recorded, not a fix.
- `main`'s push run 48051580007 on `8b4eb8f`: success; read by this batch's
  step 0. `main`'s push run 48513686732 on `ff04a97`: read by batch 7's step
  0.
- **Every commit is Verified** by GitHub's API (15 of 15), and `7f5f26f`'s
  tree is exactly the review patch's.

**Verified here,** on `ff04a97`:
- `go test ./internal/extract/`: ok.
- **Mutations of its own, each red and restored:** the Go reader forgetting
  drive letters; the Python reader forgetting a leading backslash; the diff
  capture inheriting the machine's whole environment again.

**The run's decisions, accepted:**
- Q58 as ruled: eight names, the same on every machine; `diff.svg` re-rendered
  and equal on Linux.
- F44-133 fixed without touching the limit, and a step that counts the job's
  sign-ins and fails on a 429 or more than 10 in a minute.
- F44-130 was already right in the code and untested; it is tested now.
- F44-132 measured as ruled, with nothing changed: one unexpected inconclusive
  in 187 readable fault-library logs.
- The slips the run reported (a commit made with lint red, one with typecheck
  red) were amended before any push, so the remote never held them.

**Rulings:**
- **Q59: more samples for that case (option a).** The latency judge's ranks
  come from the exact binomial for the sample count (`model/latency.go`), so
  with 50 samples a pass needs every one within budget, and with more it
  tolerates a slow one. The judge is right and stays as it is; the case
  changes, as Q39 said. n-plus-one-shared's verify readings take the smallest
  sample count at which the judge's own upper rank is below the count, so one
  slow sample cannot hold the bound. That count is computed from `UpperRank`,
  not chosen, and every other case is unchanged. `results.json` changes in
  that case's sample counts only, by this ruling. A wider budget (b) would
  test the fixture's headroom, which C1 forbids, and accepting inconclusive
  (c) would weaken the check.
- **Q60: the browser journeys sign in once (option a).** They reuse one
  signed-in session (Playwright's storage state), so the job's sign-ins stay
  well inside the limit. The limit is unchanged, and the counting step stays.

**Batch 7's prerequisite, checked here: what the owner's Claude Code setup
relies on.** In the repository's `.claude/`:
- `hooks/capture_ai_change.sh` runs after every shell command and, when
  `AGENT_AUTOMATION_TOKEN` is set, posts each commit to `POST
  /ai-change-records`, the engineering memory batch 7 retires. Without the
  token it skips quietly, so removing the endpoint breaks no session. It
  retires with the endpoint, and `settings.json` loses its entry.
- `launch.json` starts the ingest gateway; that entry goes.
- `rules/database.md`, `rules/determinism.md` and the three agents name legacy
  modules; they are corrected to what remains.
- The owner's own configuration outside the repository is not visible from
  here. If he ever added the Python MCP server (`mcp_server/`) to a client
  himself, the entry stops working when the server goes; Culprit's MCP is
  `culprit mcp`.

### Batch 7 — legacy retirement (brief, 2026-12-10)

**Findings:** F44-025, -026, -027, -028, -029, -038 and -077; F44-132 under
Q59; F44-133's remainder under Q60. The owner decided on 2026-11-23: retire.
Code, routes, screens, jobs and the Python MCP server go; **stored data
stays**: no table, row or migration is dropped or edited. Branch
`phase-44-b7`, from `origin/main`; its first commit is this review.

**Decided:**
1. **Step 0.** Confirm `main`'s push run 48513686732 on `ff04a97` by id. Then
   any Dependabot pull request open when the branch is cut. `/ci` before
   decision 2.
2. **Q59,** as ruled. Show the computed sample count from `UpperRank`, a test
   of the judge with that count and one sample over budget giving pass, and
   the case configured with it. Red first: the same test at 50 samples.
3. **Q60,** as ruled. The counting step shows the job's peak below 10 in a
   minute.
4. **The inventory, before anything is deleted.** In the report: every module,
   route, worker job, screen, image, compose service, CI job, recipe,
   environment key, import contract and document line that belongs to the five
   legacy surfaces, each found by `git grep` of its callers, and what the
   diagnostic product reads from each, which must be nothing.
   - **If the diagnostic product reads anything on the list, stop and raise
     it.** Investigations, verifications, readings, captures, the model and
     agents stay; so do Redis and arq, which the narrator's jobs use.
   - The service registry and its keys (`settings/services`) are on the list
     only if they serve the ingest gateway alone; say which.
5. **Incidents, postmortems and the change links (F44-025, -026, -038).**
   Routes, screens, navigation, hooks, worker jobs and their tests go.
   Deploy's health check moves to `/health`.
6. **Engineering memory and the Python MCP server (F44-027, -077),** with the
   `.claude/` hook and its `settings.json` entry, `AGENT_AUTOMATION_TOKEN` if
   nothing else uses it, and the `mcp_server` image from build and publish.
7. **Anomaly detection (F44-028).**
8. **The ingest gateway and Redis Streams (F44-029),** with the quickstart's
   promise of an incident; `.claude/launch.json`'s entry.
9. **What stays, held.**
   - Every retired table keeps its ORM definition where the schema-drift check
     needs it, in a module that says so and that no code path imports.
   - A test lists every table in the schema as used or retired-with-data, so a
     new table has to be one or the other.
   - `check-migration-round-trip` and the backup-restore job stay green: every
     row comes back.
10. **The record.**
   - Import contracts for removed modules go with them, never loosened.
   - `.claude/rules`, the agents, LIMITS, UPGRADING (what an upgrade leaves in
     the database, and why), ARCHITECTURE, the README and the GUIDE say what
     remains.
   - The screens job, started by hand, renders the dashboard after retirement.
     The report lists which of F44-096 to F44-128 closed because their screen
     is gone, and which remain for batch 8.

**Do NOT:**
- drop, truncate or edit a table, a row, a role's grants or an applied
  migration;
- remove anything the diagnostic product reads, or Redis and arq;
- change the remaining dashboard's look: batch 8 does that, with the owner;
- change a verdict, what counts as evidence, or an exit code;
- change the fault library's expectations beyond Q59's sample counts: if any
  other outcome changes, stop and raise it;
- weaken a gate to make its mutation test pass, or mark a test skipped or to
  fail;
- change a dependency beyond the Dependabot pull requests in step 0;
- publish, release or deploy anything beyond what `main`'s push run already
  does, or touch the ruleset.

---

## §7. Readiness (the last part)

- **The regression pass.** Rerun the whole gate set and the end-to-end
  journeys on the final `main`. Every S1 and S2 finding is closed or put to
  the owner.
- **The fresh-clone walkthroughs.** Run one on Linux, in CI, and one on
  Windows, and record both.
- **`docs/FIELD_READINESS.md`.** A verdict — ready, ready with conditions, or
  not ready — with:
  - the evidence for each criterion in §1;
  - every open finding and risk;
  - what could not be tested.
- **The field-trial runbook,** in `docs/GUIDE.md` or in a file of its own, as
  the review decides.
