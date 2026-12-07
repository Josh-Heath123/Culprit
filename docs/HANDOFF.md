# Handoff — the baton between architecture and execution

This file is the state carrier for Culprit's development. It exists because the
architecture conversation and the implementation session are different places,
and a decision that lives only in a chat transcript is a decision that gets made
twice.

**Protocol.**

- **The architecture session writes** the *Brief* line of the current phase in
  §4. It never writes run reports.
- **Claude Code writes** §4 status transitions and §5 (Last run). Where a brief
  is wrong or under-specified against the real code, it surfaces that and stops
  (§6) rather than deciding it.
- **The decisions register was retired 2026-09-12.** Decisions of record are
  `docs/DIAGNOSTIC_PLAN.md` §1 (D1–D8, with their dated amendments) and §3's
  standing invariants; their history is `git log` on both files.
- **§3 is an inbox of open questions, restored 2026-11-03.** Unresolved items
  only. Claude Code adds one when it escalates (§6) and stops on any marked
  blocking; the architecture session deletes it when answered and records the
  answer in the plan. It came back because without it, a question raised in a
  run report — the D2 revisit trigger — had nowhere to live and was dropped.
- **Phases land on `main` through a pull request** (2026-11-05). Its run on the
  merge result is the gate; a direct push changes `main` before anything has
  run. Claude Code pushes the branch, opens the pull request and runs `/ci`;
  the human merges it, after the architecture review, when every check is green.
- **Both read the whole file first.**

**CI is part of the gate set.** A phase is not complete until CI is green on the
**merge result** — `origin/main` merged into the branch — not on the branch
alone. Local `/verify` covers neither: it runs a subset of the checks, on a tree
that is not what gets merged, on Windows rather than Linux. Run `/ci` before
reporting any phase complete.

**Committing and pushing — Claude Code does it; merging — only the human**
(changed 2026-11-06, Joshua's decision). Claude Code commits its own work on
the phase branch with `git commit -F <message-file>`, pushes that branch, opens
the pull request with `gh pr create`, and runs `/ci` on it. It never pushes to
`main`, never force-pushes, and never merges or approves a pull request: the
merge is the human's, after the architecture review, and it is the one
checkpoint this protocol keeps. (The earlier refusals of `git commit` and
`git push` were most likely this file and `CLAUDE.md` saying the human commits,
which auto mode reads as a boundary, together with `ask` rules on `git push`
and `gh pr create`. Both changed together.)

**The pull request is a draft until the run has finished** (2026-11-11). Claude
Code opens it with `gh pr create --draft` and marks it ready with `gh pr ready`
only when its run report is committed and pushed, as the last thing before it
stops. A draft cannot be merged, so a merge can no longer land ahead of the run.
That is what happened to Phase 35 part 2: it was merged while its re-audit was
still fixing things, and those fixes were left on the branch. Before every push
it checks `gh pr view --json state`. If the pull request is already merged, it
pushes nothing more to that branch and stops and reports what is not on `main`.

**The one rule that makes this work:** a phase does not advance on a red gate,
and Claude Code does not auto-start the next phase. One human keystroke per
phase is not friction — it is the review checkpoint, and it is the only place a
wrong architectural turn gets caught before it is built on.

---

## §1. Where things stand

| | |
|---|---|
| Plan of record | `docs/FIELD_READINESS_PLAN.md` (Phase 44), from 2026-11-21: the audit and optimisation of the whole application before the first field trial. `docs/DELIVERY_PLAN.md` (40–43), `docs/PERFORMANCE_PLAN.md` (36–39) and `docs/DIAGNOSTIC_PLAN.md` (26–35) are complete; D1–D8, the standing invariants and P1–P8 still bind. |
| Current phase | **44, batch 5 — the interface** — `complete, awaiting review` (PR #89; §5). Every decision done; #81 left out (Q51); 33 findings on the screens (F44-096 to F44-128), none fixed, the dashboard unchanged. Brief: `docs/FIELD_READINESS_PLAN.md` §6, "Batch 5 — the interface", under §2's rules: step 0 with the open Dependabot pull requests merged in first, the dashboard's screens rendered in CI and judged but not changed, F44-094 and F44-095, one convention for exit codes, help, `probe -f`, where errors send people, bounded MCP answers, `verify` with no readings. Step 0: `main`'s push run 47848080121 on `d88008d`. |
| Previous phase | **44, batch 4 — gates that are gates — merged as `d88008d` (PR #80) and signed off 2026-12-07.** Runs 47825745104 (the merge result) and 47828621932 (the report) green on every job, read from GitHub; Q50 ruled (the migration edit stands, §2 carries the exception); mutations by the architecture session red, two survivors made F44-094 and F44-095. Recorded in `FIELD_READINESS_PLAN.md` §6, "Review of batch 4". |
| Deploy | **Paused, 2026-11-05 — Joshua's decision.** `culprit-vm` is taken offline: it had served an unpatched, pre-Phase-14 API publicly since August. From Phase 32.2, `deploy` runs only when started by hand. Phase 33 builds against a local control plane; "deploy must be green by Phase 33" (2026-09-12) is superseded (`DIAGNOSTIC_PLAN.md`, Phase 33, "Added 2026-11-05"). |
| Branch | `phase-44-b5`, to be cut from `origin/main` = `d88008d`. Its first commit is the review, signed: `git apply ../phase-44-b5-review.patch`, then `git commit -F ../phase-44-b5-review.txt` (`docs/FIELD_READINESS_PLAN.md`, `docs/HANDOFF.md`, `CLAUDE.md`). Scratch work goes to `../audit-44/`, never into the repository. Open a draft pull request and mark it ready when the run report is committed; if the run stops on a question, it stays a draft. Run `just lint`, the full typecheck and the self-check before every push, and the local gates one at a time, in the foreground. Do not stage `shared/uv.lock`. Do not run the fault library locally. |
| Blocking questions | None. |

---

## §3. Open questions

Unresolved items only. Numbering continues from the retired list, so a number
is never reused.

| # | Question | Raised | Blocks |
|---|---|---|---|
| Q51 | **Dependabot #81 (Caddy 2.11.7 → 2.11.9) was left out.** It turns `scripts/tests/test_caddy_build.py::test_the_graph_is_caddy_with_the_ruled_pins` red: that test pins `caddyserver/caddy/v2 v2.11.7` and its `go.sum` line. Rule the new pins, or keep 2.11.7. If 2.11.9: it asks for go-jose v4.1.6 itself, so that `replace` would be redundant; it asks for x/net v0.60.0, so x/net's stays. | 2026-12-07, batch 5 step 0 | nothing |
| Q52 | **Four MCP tools cannot narrow an answer cut to the bound** (`culprit_system_model`, `culprit_explain_connection`, `culprit_diagnose`, `culprit_verify`). Their notice says so and names `--max-answer-bytes`. Add an argument (for example a component filter on the system model, or fault-tree depth on diagnose)? Decision 8 says adding one is a question. | 2026-12-07, batch 5 decision 8 | nothing |
| Q53 | **Invariant subjects and `*` patterns disagree within the code.** The comment on `checkSubject` (`cli/internal/extract/policy.go:192`) says a pattern is refused for invariants; but invariants are validated through it (`policy.go:149`) and nothing before refuses one, so `invariants[].subject: "http:orders-api/*"` is accepted (read from the code; not run). `docs/MANIFEST.md` makes no claim either way. Which is intended? Found writing the reference. | 2026-12-07, batch 5 decision 7 | nothing |

---

## §4. Phase ledger

Status values: `not started` · `in progress` · `gates red` · `awaiting decision` ·
`complete`.

| Phase | Title | Status | Brief |
|---|---|---|---|
| 26 | Truth repair and the three-plane schema | **complete** | Signed off 2026-09-09. All five acceptance criteria met (criterion 1 as reworded). Verification quality was the bar for every phase after this one. |
| 26.1 | `configured_facts` value safety | **complete, pending commit** | Signed off 2026-09-09. Caught two defects in the brief itself: the CHECK as specified would have inverted its own intent against `value NOT NULL DEFAULT 'null'::jsonb`, and the guarantee was narrower than §2.2 claimed. Both corrected. |
| 27 | The system model (the circuit) | **complete, pending commit** | Signed off 2026-09-09. Found two defects in the plan itself (field 11's networkx contradiction, criterion 2 unsatisfiable) and four real regressions in its own work, including `--export` laundering `declared_by` so a later apply could delete an accepted topology suggestion. Correlation ignoring `connections.kind` correctly deferred — now carried into Phase 32. |
| 28 | CLI, extractor protocol, intent extraction | **complete, pending commit** | Signed off 2026-09-09. Three audit rounds, eight defects, all found and fixed — including a chain where three fixes each introduced the next leak. That chain produced standing invariant 11. Publication deferred to Phase 29. |
| 29 | The divergence engine | **complete** | Merged (PR #16). Publication still deliberately not done — §4's own condition (a confirmed finding in a project neither written nor controlled by us) has not been met. |
| 30 | Environment capture and cross-env diff | **complete** | Signed off 2026-09-12. Both audits clean 2026-09-10; the deploy failure is not attributable to it, and deploy left the phase gate the same day (§1). |
| — | **VM remediation** | **paused — the VM is offline (Joshua, 2026-11-05)** | Not before a hosted demo is wanted, at publication. Then: `scripts/backup.sh` first; `culprit env capture` and `culprit diff` against `.env.prod.example` before any hand edit; add only the missing keys and never regenerate an existing role's password; `IMAGE_REGISTRY=ghcr.io/josh-heath123/culprit`; log the VM into ghcr; deploy by hand (`workflow_dispatch`); verify with `alembic current`. |
| 31 | Probes | **complete** | **Signed off 2026-11-03** (architecture session): merged via PR #19 (`a3f110a`), CI green on every job after two ambient dependency fixes (`335aa3b`, `96ac919`). Criteria 3 and 4 met; 1 and 2 carried into 31.1. History — as of 2026-09-12: built and locally green; CI not run. Criteria 3 and 4 PASS; 1 and 2 only partly demonstrable without the demo stack. One enforced invariant was deliberately changed (the binary-wide `net/http` ban, replaced by a per-package one) and one role was widened (`anomaly-detector` SELECT on `connections`) — both argued in §5 and both wanting a human eye. Q12 answered: both surfaces exist. (Carried from the retired Q12: Phase 30 field 4 asked capture for DNS resolvability, TLS certificate expiry and reachable ports, and built them as passive CONFIGURED facts — `component:X dns_resolves` and the like — that stop at a handshake, reading field 17 as "no application requests". Phase 31's own field list names `probe.net.dns_resolve`, `probe.net.tcp_connect` and `probe.net.tls_validity`. **Phase 31 must either re-site them as probes or state that both exist and why.**) **Review 2026-11-03:** every open item decided — `DIAGNOSTIC_PLAN.md`, end of Phase 31. To complete: the human commits, then `/ci` green on the merge result, then merge. |
| 31.1 | Close the probe loop | **complete** | **Signed off 2026-11-04** (architecture session): PR #20 (`4f69ab3`), CI green on the merge result (run 41789133416). Criteria 2 and 4 refined and the auditor's risks decided — `DIAGNOSTIC_PLAN.md`, end of Phase 31.1. **Brief (2026-11-03):** `DIAGNOSTIC_PLAN.md` Phase 31.1, all 17 fields. Phase 31 is merged; the branch `phase-31.1-probe-loop` is cut from `origin/main` = `a3f110a`, with the sign-off as its first commit. Order within the phase: the two gate repairs first — the boundary allowlist (it must exist before anything else lands under `cli/internal/`) and the emptied `.trivyignore` — then expectations, then data sources, then the demo-stack criteria. Replace the whole of §5 with this run's report. Do not stage `shared/uv.lock`. |
| 31.2 | Present what works | **complete** | **Signed off 2026-11-04** (architecture session): PR #21 green on every job; the review's five corrections and the lockfile change verified on disk in `a18c73e`, with the self-check's numbers evidenced in §5. **Brief (2026-11-03):** `DIAGNOSTIC_PLAN.md` Phase 31.2, with `docs/PRODUCTISATION.md` as its requirements — §5, §6 and §10 apply now; the redesign (§2) and the video (§7) belong to Phase 32.1. Present only what works. The web UI is made honest here, not restyled. **Go-ahead 2026-11-04:** the branch `phase-31.2-present-what-works` exists, cut from `origin/main` = `4f69ab3`. Read Phase 31.2 in the plan including "Carried in from Phase 31.1". **Review 2026-11-04 (before CI):** justfile fix ratified with one change (types generated from the lockfile, as CI does); criterion 4 refined; five README and LIMITS corrections to make on this branch before merge — `DIAGNOSTIC_PLAN.md`, end of Phase 31.2. The last-admin guard is Phase 32's third item. |
| 32, part 1 | The isolation walk | **complete** | **Signed off 2026-11-04** (architecture session): PR #22 (`972f288`), CI green on the merge result with the fault library 6/6 on Linux (run 41815764073). Criteria 1 and 3 refined; decisions at the end of Phase 32 in `DIAGNOSTIC_PLAN.md`. **Brief (2026-11-04):** `DIAGNOSTIC_PLAN.md` Phase 32 — all 17 fields, read with "How Phase 32 is run" at the end of the section, which wins where they differ. This run is **part 1 only: the walk, in the binary** — no migration, no API, no frontend, no worker change; those are part 2. Order: the two carried-in items first (CONFIGURED values rendered as shapes; the generated catalogue mirror), then the shared Investigation model and its conformance fixture, then `internal/isolate` and `culprit diagnose`, then the fault library and its CI job. Branch `phase-32-isolation-walk`. Replace §5 with this run's report. Do not stage `shared/uv.lock`. |
| 32, part 2 | The investigation in the control plane | **complete** | **Signed off 2026-11-04** (architecture session), subject to the quickstart verification on `main` recorded in §5. Merged via PR #23 (`a22da56`). Decisions at the end of Phase 32 in `DIAGNOSTIC_PLAN.md`. **Brief (2026-11-04):** `DIAGNOSTIC_PLAN.md` Phase 32 — "How Phase 32 is run", then "Part 2 — the investigation in the control plane" at the end of the section, which holds the work order, the criteria and what not to build. Branch `phase-32-control-plane`. Order: the carried-in items first (the token grant, the symptom's attestation, untested versus unexplored branches; then the last admin), then storage, the API, the view, the correlation engine's removal, and the quickstart, README and LIMITS last. Replace §5 with this run's report. Do not stage `shared/uv.lock`. |
| 32.1, part 1 | The system, on the Investigation screens | **complete** (PR #24 merged, run 41875987970 green) | **Reviewed 2026-11-04** (architecture session); look approved by Joshua on the screenshots. PR #24 (`bd29351`). Decisions at the end of Phase 32.1 in `DIAGNOSTIC_PLAN.md`. |
| 32.1, part 2 | Everywhere else | **complete** (PR #25 merged, `072fb4f`) | **Signed off 2026-11-05** (architecture session), subject to the final run on `e97189f` being recorded green — 32.2's first step. Decisions at the end of Phase 32.1 in `DIAGNOSTIC_PLAN.md`. History: 2026-11-04: `2a851ee`, PR #25; run 41916090503 red on `e2e` only (quickstart bootstrap, Linux bind-mount ownership), fixed in the justfile, awaiting commit and CI. SARIF upload accepted (`self-check` green). Screenshots of every route were committed for review and removed from the tree in Phase 32.2 (they remain in history at `072fb4f`). **Brief (2026-11-04):** `DIAGNOSTIC_PLAN.md` Phase 32.1 — "Joshua's review of the screenshots" and "Part 2 — everywhere else" at the end of the section, which hold the four review changes, the work order, the criteria and what not to build; field 14 as refined applies. Requirements: `docs/PRODUCTISATION.md` §2, §4, §7 and §8. First confirm with `gh` that PR #24 is merged with CI green; if not, stop. Follow the work order: the review changes first, the fresh-eyes review last. Branch `phase-32.1-part-2`. Replace §5 with this run's report. Do not stage `shared/uv.lock`. |
| 32.2 | Close-out | **complete**, **signed off 2026-11-05** (architecture session) — `2e05980`, `2e187fc` on `main`; run 42083753833 green, `deploy` skipped; Images run 42084489435 green (§5) | **Brief (2026-11-05):** `DIAGNOSTIC_PLAN.md` Phase 32.2 — its work order, criteria and what not to do. Two commits: line endings alone first (message `..\phase-32.2-1-line-endings.txt`; stage it and stop for the human to commit), then everything else (`..\phase-32.2-2-close-out.txt`). Record PR #25's final run first. Branch `phase-32.2-close-out`. Replace §5 with this run's report. Do not stage `shared/uv.lock`. |
| 33, part 1 | The agent, standing alone | **complete** (PR #27 merged, `57541e3`) | **Signed off 2026-11-06** (architecture session): every criterion executed by the tests and by `phase-auditor` on the real binary; the image check's Linux-only failure found by the audit and fixed before merge. Decisions at the end of Phase 33 in `DIAGNOSTIC_PLAN.md`. |
| 33, part 2 | The agent meets the control plane | **complete** (PR #28 merged, `58e7593`) | **Signed off 2026-11-10** (architecture session): every check on the pull request green, code scanning included after Q18; the CI-only criteria 8–10 verified to run and unable to skip. Decisions at the end of Phase 33 in `DIAGNOSTIC_PLAN.md`. |
| 33, part 3 | The operator's surface | **complete** (PR #31 merged, `e125b4b`) | **Signed off 2026-11-10** (architecture session): every pull-request check green; the Kubernetes recipe Ready in CI's kind cluster; every "cannot" in `SECURITY.md` held to a test by CI. Q19 ruled. Decisions at the end of Phase 33 in `DIAGNOSTIC_PLAN.md`. |
| 34, part 1 | The loop, in the binary | **complete** (PR #32 merged, `2ef3da6`) | **Signed off 2026-11-10** (architecture session): every check green; one conformance fixture read by Go and Python; the fault library 11/11 in CI. Q20 and Q21 ruled; criterion 3 refined. Decisions at the end of Phase 34 in `DIAGNOSTIC_PLAN.md`. |
| 34, part 2 | Outcomes in the control plane | **complete** (PR #33 merged, `0effc53`) | **Signed off 2026-11-11** (architecture session): every check green; the wrong-fix and right-fix loop asserted through a real agent in CI; the e2e race fixed by waiting, not loosening. Decisions at the end of Phase 34 in `DIAGNOSTIC_PLAN.md`. |
| 35, part 1 | The agent surface | **complete** (PR #34 merged, `60d2c92`) | **Signed off 2026-11-11** (architecture session): every criterion run in CI — the MCP loop through the real binary on Linux in the fault-library job, unfilterable; `e2e` did not run on the pull request (ambient, Q24), so part 2's step 0 confirms `main`'s push run green. Q22–Q24 ruled. Decisions at the end of Phase 35 in `DIAGNOSTIC_PLAN.md`. |
| 35, part 2 | The narrator | **complete** (PR #35 merged, `ac0a939`; its last commits through PR #36) | **Signed off 2026-11-11** (architecture session): every check on the pull request and on `main`'s push run green, read from GitHub; step 0 met. Parity's widening (`8a09d7e`) is honest; Phase 36 part 2 narrows it. Merged before the run finished, so the re-audit's fixes (`ec05453`) and the run report (`356012e`) landed with the close-out. Decisions at the end of Phase 35 in `DIAGNOSTIC_PLAN.md`. |
| 35, close-out | Land the re-audit's fixes; the review's corrections | **complete** (PR #36 merged, `08f7d65`) | **Signed off 2026-11-12** (architecture session): `main`'s push run 43167772415 green on every job; criteria 1–5 executed, each shown red before the change. Q25 ruled: item 4 and criterion 6 are withdrawn, because the brief rested on a wrong LIMITS sentence. The first run under the draft pull request rule, and it held. Decisions at the end of Phase 35 in `DIAGNOSTIC_PLAN.md`. |
| 36, part 1 | Budgets and the measurement | **complete when `main`'s push run on `716205f` is green** (PR #37 merged) | **Signed off 2026-11-12** (architecture session): every check on the pull request green, read from GitHub. The phase-auditor recomputed every rank with exact fractions and fuzzed Go against Python on 40,000 inputs; its two NOT MET findings were fixed and counted at the server. Three corrections are carried into part 2. Decisions at the end of Phase 36 in `PERFORMANCE_PLAN.md`. |
| 36, part 2 | The walk sees slow | **complete** (PR #38 merged, `d785af4`; `main`'s push run 43250669431 green) | **Signed off 2026-11-12** (architecture session): every check on the pull request was green, read from GitHub. The library's latency fault roots at inventory-service and verifies; a wrong fix gives `not_resolved`; without budgets it is `inconclusive`. Q21 is closed. Q26 is ruled, and Q27 corrected its premise. Decisions are at the end of Phase 36 in `PERFORMANCE_PLAN.md`. |
| 37, part 1 | Reading the database safely | **complete** (PR #39 `b3ef508`, close-out PR #40 `ee3e19e`) | **Signed off 2026-11-12** (architecture session): a read-only session refused at the server in CI; the demo's database is seeded; index facts are found both ways. Q27 ruled package isolation, built in the close-out. Decisions are at the end of Phase 37 in `PERFORMANCE_PLAN.md`. |
| 37, part 1 close-out | Package isolation; one schema for both manifest readers | **complete** (PR #40 merged, `ee3e19e`) | **Signed off 2026-11-12** (architecture session): every check on the pull request was green, read from GitHub. The audit's two attacks no longer type-check; each boundary package has one non-test file. The CodeQL alert was answered by redesign. Q28 is ruled (strict typing and a differential corpus, in part 2); Q29 is ruled. Decisions are at the end of Phase 37 in `PERFORMANCE_PLAN.md`. |
| 37, part 2 | Statements and plans | **complete when `main`'s push run on `1b2496b` is green** (PR #41 merged) | **Signed off 2026-11-13** (architecture session): every check on the pull request was green, read from GitHub. The generic plan comes from a prepared statement under `force_generic_plan` (the brief was wrong). `(category, sku)` brings the statement within budget, which `category` alone does not. Q28's corpus holds 5,684 manifests. Q31 and Q32 are ruled. Decisions are at the end of Phase 37 in `PERFORMANCE_PLAN.md`. |
| 37, part 3 | The database in the walk | **complete** (PR #42 `1d20322`, PR #43 `883e9b2`, PR #44 `4619099`) | **Signed off 2026-11-17** (architecture session): PR #44's last run 44072232611 green, read from GitHub; existing test faults unchanged; Q35's criteria met in CI over two runs; Q36 applied. Phase 37 is complete. Decisions are at the end of Phase 37 in `PERFORMANCE_PLAN.md`. |
| 38, part 1 | Bundles | **complete** (PR #45, `3d9fb33`) | **Signed off 2026-11-17** (architecture session): run 44088509299 green on every job, read from GitHub; the report's commit green on attempt 2 of 44091691574. Decisions accepted; Q37 ruled. Recorded at the end of Phase 38 in `PERFORMANCE_PLAN.md`. |
| 38, part 2 | Lists | **complete** (PR #46, `02bae0d`) | **Signed off 2026-11-17** (architecture session): run 44167165860 green on every job on attempt 1, read from GitHub; the criteria checked on disk in place of the audits the run did not reach. The demo's count of 0 is accepted and carried to Phase 39 part 2. Phase 38 is complete. Recorded at the end of Phase 38 in `PERFORMANCE_PLAN.md`. |
| 39, part 1 | The measurement | **complete** (PR #47, `6b0de5d`) | **Signed off 2026-11-18** (architecture session): the report's commit green on every job (run 44189651276), read from GitHub; the real-Postgres tests rerun, and two mutations shown red; the run's three decisions accepted. Recorded at the end of Phase 39 in `PERFORMANCE_PLAN.md`. |
| 39, part 2 | The walk and the fault | **complete** (PR #48, `33df658`) | **Signed off 2026-11-18** (architecture session): runs 44321940704, 44326796071 (the report) and 44327031951 (`main`'s push) green on every job, read from GitHub; Q38–Q40 ruled and carried out; the walk's and `verify`'s tests rerun and two mutations of the join shown red; the run's seven decisions accepted, the first amended by C1. Phase 39 is complete, and with it `PERFORMANCE_PLAN.md`. Recorded at the end of Phase 39 there. |
| 40, part 1 | The new identity: the dashboard | **complete** (PR #49, `624c6e3`) | **Signed off 2026-11-18** (architecture session): runs 44340916627 and 44346373804 (the report) green on every job, read from GitHub; C1 met over two runs; three mutations shown red; the run's five decisions accepted, the third amended by C2 (the focus ring). Recorded in `DELIVERY_PLAN.md`, Phase 40, "Review of part 1". |
| 40, part 2 | The new identity: the repository | **complete** (PR #50, `cdc5032`) | **Signed off 2026-11-19** (architecture session): runs 44386033657 and 44390448565 (the report) green on every job, read from GitHub; four mutations shown red; nothing lost in the move to `docs/GUIDE.md`; the README criterion amended; a stale LIMITS entry rewritten. Phase 40 is complete. Recorded in `DELIVERY_PLAN.md`, Phase 40, "Review of part 2". |
| 41 | The gate | **complete** (PR #51, `3928f0a`) | **Signed off 2026-11-19** (architecture session): runs 44503311197, 44516832208 and 44519127072 (the report) green on every job, read from GitHub; wall time 12.4 to 13.3 minutes, from 22.0 to 24.2; three mutations shown red; the target missed by about a minute and accepted, `e2e (stub)`'s quickstart build bounding it; caching not now; C3 carried. Recorded in `DELIVERY_PLAN.md`, Phase 41, "Review". |
| 42 | Ownership on the record | **complete** (PR #53, `bb92e48`) | **Signed off 2026-11-19** (architecture session): runs 44534379764, 44543993249 and 44546655296 (the report) green on every job, read from GitHub; `reuse lint` and the map rerun, two mutations shown red; the header commit insertions only; Q41 ruled (#3 fixed; #2 and #4 dismissed by the owner); `AUTHORSHIP.md`'s merge fact corrected. Recorded in `DELIVERY_PLAN.md`, Phase 42, "Review". |
| 43 | Authenticated | **complete** (PR #55, `090cc4b`) | **Signed off 2026-11-19** (architecture session): runs 44573995497, 44579250490 and 44581822123 (the report) green on every job, read from GitHub; every commit Verified; 56 action references pinned and two mutations shown red; the verifies to be tightened as C4. The delivery plan is complete. Recorded in `DELIVERY_PLAN.md`, Phase 43, "Review". |
| 43, close-out part 1 | Q42 and Q43 | **complete** (PR #64, `527d965`) | **Signed off 2026-11-20** (architecture session): runs 44748685372 and 44750683640 (the report) green on every job, read from GitHub, `narration-parity` included; every commit Verified; the run's mutations confirmed, and five of the architecture session's own, one surviving (C5). Recorded in `DELIVERY_PLAN.md`, Phase 43, "Review of the close-out, part 1". |
| 43, close-out | C4, the signer workflow, and C5 | **complete** (PR #65, `91f62fb`) | **Signed off 2026-11-20** (architecture session): runs 44760584788, 44766464671 and 44768657523 (the report) green on every job, read from GitHub; `cli-release.yml` by hand on the branch, 44758619408 and 44766453375, verified with both flags; every commit Verified; six mutations shown red by the architecture session. `main`'s push run 44798857512: green on every job, with `publish`'s guard and tightened verify passing on all five images. Phase 43 and the delivery plan are complete. Recorded in `DELIVERY_PLAN.md`, Phase 43, "Review of the close-out, part 2". |
| — | Housekeeping: the Dependabot backlog | **complete** (PR #66, `b9ea38c`) | **Signed off 2026-11-21** (architecture session): runs 44803269241 and 44805484085 (the report) green on every job, read from GitHub; the six closed as merged; every commit Verified; each lockfile moved only its bump. `main`'s push run 44877153270: green on every job, `publish` included. Q45 ruled (dismiss alert #9: the path is unreachable, counted at runtime). Recorded in `DELIVERY_PLAN.md`, Phase 43, "Review of the housekeeping". |
| — | Housekeeping, part 2: the last alerts | **complete** (PR #70, `ddb275e`) | **Signed off 2026-11-21** (architecture session): runs 44879138798 and 44880245200 (the report) green on every job, read from GitHub; #67, #68 and #69 closed as merged; alert #9 dismissed under Q45; every commit Verified. `main`'s push run 44881325932: red on `e2e (stub)` (the agent's Kubernetes and systemd recipes), where the same tree passed on the pull request; Phase 44 part 1's step 0 attributes it. Recorded in `DELIVERY_PLAN.md`, Phase 43, "Review of the housekeeping, part 2". |
| 44, part 1 | The audit | **complete** (PR #71, `6f64f69`) | **Accepted 2026-11-23** (architecture session): runs 44887167519 and 44888134489 (the report) green on every job, read from GitHub; 92 findings (6 S1, 15 S2), every S1 reproduced; `main`'s push run 45125493937: green on every job. The dashboard's screens move to CI (batch 5). Recorded in `FIELD_READINESS_PLAN.md` §6. |
| 44, batch 1 | Secrets stay in | **complete** (PR #72, `f694cb6`) | **Signed off 2026-11-23** (architecture session): runs 45169821500 and 45171911160 (the report) green on every job, read from GitHub; every S1 reproduction clean against the merged binary; three mutations of its own red. `main`'s push run 45216449983: green on every job. Recorded in `FIELD_READINESS_PLAN.md` §6. |
| 44, batch 2 | Facts that hold | **complete** (PR #73, `760cdfd`) | **Signed off 2026-11-24** (architecture session): runs 45232041694 and 45234466757 (the report) green on every job, read from GitHub; the fault library unchanged; four mutations of its own red. `main`'s push run 45425513632: red on `e2e (none)`'s quickstart, where the same tree passed on the pull request, and every image published anyway (F44-008); batch 3's step 0 attributes it. Q47 and Q48 ruled. Recorded in `FIELD_READINESS_PLAN.md` §6. |
| 44, batch 3 | Reliable under strain | **complete** (PR #74, `028ace7`) | **Signed off 2026-11-26** (architecture session): run 45774432693 (the merge result) green on every job, read from GitHub; Q49 ruled mid-run; six mutations of its own red. `main`'s push run 45800399101: green on every job, `publish` starting after `gate` (F44-008's proof). Recorded in `FIELD_READINESS_PLAN.md` §6. |
| 44, batch 4 | Gates that are gates | **complete** (PR #80, `d88008d`) | **Signed off 2026-12-07** (architecture session): runs 47825745104 (the merge result) and 47828621932 (the report) green on every job, read from GitHub; every commit Verified; the run's mutations confirmed and eleven of its own, nine red and two surviving (F44-094, F44-095, to batch 5); Q50 ruled. `main`'s push run 47848080121: green on every job, `publish` after `gate`. Recorded in `FIELD_READINESS_PLAN.md` §6. |
| 44, batch 5 | The interface | **complete, awaiting review** (PR #89) | Every decision done, each new test red first; step 0's Dependabot merges (#81 left out, Q51); the screens job, started by hand only, its harness fixed twice in the open (F44-096) and its artifact of record run 47875067592; 33 findings on the screens, the dashboard unchanged; run 47875088877 (the merge result) green on every job. Report: §5. |

**Standing task, not a phase — new advisories should be found on `main`, not
mid-phase.** *(Folded into Phase 32.2, 2026-11-05.)* Three times now — OpenSSL in September, then PyJWT, certifi and
urllib3, then aiohttp, Pillow, filelock, pyasn1 and the Caddy build, both on
2026-11-03 — advisories published against pinned dependencies while a phase
sat waiting blocked that phase's CI. Add a weekly `schedule:` trigger that runs
the build-and-scan job on `main` (the image push and `deploy` steps already
require `github.event_name == 'push'`, so a scheduled run cannot publish or
deploy). A red scheduled run is then fixed in its own small pull request.
Dependabot security updates, a repository setting Joshua can turn on, would
open those pull requests by themselves. Its own commit, not folded into a phase.

**Standing task, not a phase — `CLAUDE.md` size budget.** *(Folded into Phase 32.2, 2026-11-05.)* It is 37.2 KB
(~9.3k tokens loaded every session) and grew during Phase 26. Phase 26's
criterion was accuracy and that was met; size was never stated, which was an
ambiguity in this file's brief. Target **under 8 KB**: keep what the product is
now, the current phase and branch, the scope ceilings, the commands table, the
CRLF warning, and a pointer to `docs/DIAGNOSTIC_PLAN.md`. Move the determinism
and database material out — `.claude/rules/` already carries it and loads only
when the relevant files are touched. Move the phase-by-phase history out — the
three plan documents already hold it and load on demand via `@` imports. Do this
as its own commit, not folded into a phase.

---

## §5. Last run

Claude Code overwrites this section at the end of every `/next`. Earlier
reports are in `git log -p docs/HANDOFF.md`.

```
Phase:        44, batch 5 — the interface (FIELD_READINESS_PLAN.md §6)
Branch:       phase-44-b5, cut from origin/main = d88008d. 5b6cbc4 the review
              (../phase-44-b5-review.patch, .txt; git apply --check clean;
              signed, %G? = G), then step 0's merges and one commit per
              decision. PR #89, a draft until this report is committed.
Run:          2026-12-07, by the owner's instruction (the brief).
Status:       EVERY DECISION DONE; one Dependabot bump left out and raised
              (Q51). Each new test or gate shown red first by the case its
              decision names. The dashboard unchanged: the screens were
              rendered, judged and recorded (33 findings, F44-096 to
              F44-128). The fault library's results.json unchanged (run
              47860603935: "The committed results are this run's" success in
              all four shards); not run locally. No migration. Nothing
              published, released or deployed; the ruleset untouched;
              shared/uv.lock never staged. Every commit signed (G).

STEP 0
  Main's push run 47848080121 on d88008d: success; gate ended 15:15:06,
  every publish started 15:15:09.
  Dependabot, merged one at a time, signed, with the suites each touches:
    #78 c4936cd (mcp_server filelock): mcp suite 21 passed.
    #79 ee9f599 (worker filelock): worker suite 105 passed.
    #76 6771618 (react-router): npm ci, 22 tests, build and lint.
    #82 a090702 (github-actions group, 5 updates; supersedes #77):
        scripts 833 passed, 6 skipped.
    #83 e3140fd (otel/sdk/log 0.22.0 -> 1.47.0, all otel to 1.47.0):
        test_caddy_build 4 passed; amd64 and arm64 read-only builds.
    #84 acee50b (chi 5.4.0): go.sum conflict resolved by go mod tidy on
        the merged go.mod; tidy left go.mod as merged, and the chi
        checksums are Dependabot's.
    #85 3b03f73, #87 4b39a60: subsumed by #83 (merge tree = HEAD).
    #86 d236718 (cross-spawn); #88 49c1051 (minimatch, shadcn): lock
        regenerated by npm install from HEAD's; the result is exactly
        #76 ∪ #86 ∪ #88, version and integrity per package.
    #81 (caddy 2.11.7 -> 2.11.9) LEFT OUT: it turns
        test_caddy_build::test_the_graph_is_caddy_with_the_ruled_pins red
        (it pins v2.11.7 and its go.sum line). Its merge was undone
        locally, never pushed. Q51.
  /ci before decision 2: run 47860603935 on 49c1051 (the merge result;
  origin/main already in the branch): 20 success, 3 skipped (publish,
  build / publish, deploy); PR #89 26 pass, 3 skipping; the five alert
  queries empty.

DECISIONS (red logs and mutations in ../audit-44/b5/)
2 1a00812, d1672f1, 8cd92f1, f137044, 30c942b  The screens job.
  - Started by hand only: ci-cd.yml input `screens` and a `screens` job,
    `if: github.event_name == 'workflow_dispatch' && inputs.screens`;
    publish and deploy carry `&& !inputs.screens`. Shown from the
    workflow before any run (test_ci_workflow.py evaluates every
    condition for every hand-started run): red with no job, then red
    with the job and publish unguarded ("publish runs on a run started
    for the screens"). Every screens run: publish, build / publish and
    deploy skipped.
  - frontend/screens/screens.spec.ts: every route in src/routes/ at 390,
    768 and 1440 px; populated, empty, error, loading and overflowing
    (states made in the browser on /api/, never /api/auth/); the login's
    error from a wrong password; console errors, horizontal overflow and
    text below WCAG AA recorded in manifest.json. The incident and
    incident-postmortem routes are UNTESTED: the e2e stack holds no
    incident (the incident tables are read-only history).
  - The first run (47863697466) passed, and its review found it worthless
    for every state but populated: 186 screenshots, 42 distinct, every
    synthetic state a byte copy of the populated one (F44-096). go()
    moves without a page load, so the dashboard's query cache answered
    every state. The fix is the harness's, not the dashboard's:
      8cd92f1 adds the check alone; run 47869386939 RED on it, naming 24
        states that answered none of the page's requests.
      f137044 each state from a fresh page load and sign-in (5 in all,
        within the API's 10 a minute). Run 47871404209: 138 distinct
        pictures; the check named one state, settings-agents--loading,
        whose picture is drawn (skeletons) — it reused a request an
        earlier page made, still held.
      30c942b a state fails only if it answered nothing AND its picture is
        the populated one at every width; all 24 of the red run met both.
        The 36 pictures still equal to populated are recorded
        (samePictureAsPopulated) and are honest: not-found and
        postmortem-new ask nothing; incidents and agents are empty already.
    The artifact of record: `screens` of run 47875067592 on 30c942b
    (success; publish, build / publish and deploy skipped): 187 files, 138
    distinct pictures, 36 equal to populated (all honest), overflow as
    below, nothing below AA by the in-page computation. The drawn states
    were judged on run 47871404209's artifact, the same capture (the same
    138 distinct, the same 36, the same overflow figures); the populated
    pictures on run 47863697466's, which were drawn.
3 5f2000a  F44-094, F44-095. Red: the voyageai plant in app.narrate kept
  all eight contracts; a net/rpc plant passed the old commands test.
  Both now fail (../audit-44/b5/d3/).
4 3fddf58  Exit codes: 0 clean, 1 a result to stop on, 2 could not run, 3
  nothing checked. One table (exitcodes.go) states every command's codes
  in its help, held by a test over every runnable command. Red: d4-red.log.
5 bfd50b5  Help (F44-032, -033, -073). Red: d5-red.log (four commands
  unnamed and DIAGNOSTIC_PLAN.md in the root help; `version` unknown;
  three backticked usages; no examples; no http: target). Mutation:
  restoring diagnose --state-dir's backtick turns the flag test red.
6 f9b7adf  probe -f (F44-034): its default was "culprit.yaml", which
  resolveManifestPath takes as explicit, so it never searched upward. Test
  first: from a subdirectory, exit 2 "cannot find the file"; now every -f
  is one constant. d6-red.log.
7 83a257b  Where errors send people (F44-074). docs/MANIFEST.md, every
  field of the shared schema (64), held by test_manifest_reference.py (red
  with no file). internal/docs: the user's documents by GitHub URL, each
  held to exist. Eleven messages named a plan, a section, a phase or a
  repository path; all gone (and the API's twin of one, and the
  installer's last line). The literals test covers cmd/culprit AND
  internal/ (the brief names cmd/culprit; internal/ builds the messages
  the same user reads). Mutation: a plan name and a finding number added
  to version's help: red. LIMITS says the links are main's.
8 6b0d1d6  MCP (F44-075, -076). Both copies stay; each answer at most
  40,000 bytes of JSON (--max-answer-bytes; <= 0 refused). Over it,
  whole items from the end of the largest list first; "truncated": true;
  shown, left_out, why, and how to narrow (check: fewer components, no
  unverifiable; probe: fewer probes; the other four say they cannot be
  narrowed: Q52). Tests at the bound and one item past it. One bug found
  on the way (all lists emptied -> the stale uncut answer returned), its
  test shown red on it. One test first passed vacuously on cobra's own
  "unknown flag" text, and was tightened. GUIDE now says what answers
  carry and names the tests that hold it: check_no_llm_imports.py over
  every Go file in cli/, and every MCP call in mcp_test.go (text block
  == structured answer).
9 61251e6  verify with no readings (F44-091): "nothing to measure again:
  investigation <id> recorded no readings ... run culprit diagnose again
  where its probes can reach the system ... --from". Exit 2. Test first
  (d9-red.log), on a real walk that records none (`diagnose api`).

EXIT CODES TODAY (from the code)
  command                  0                      1                     2      3
  intent                   ran                    —                     error  —
  env capture              ran                    —                     error  0 facts captured
  check                    clean                  findings >= --fail-on error  0 facts extracted
  diff                     clean                  findings              error  both captures 0 facts
  probe                    no fail                >= 1 fail             error  no pass or fail reading
  diagnose                 complete               partial               error  —
  verify                   verified               other verdict         error, no readings  —
  agent verify             intact                 broken                unreadable  empty log
  agent, init, pair, mcp, version, help, completion: 0 ran, 2 error.
  cobra's usage errors: 2. No command fell outside the convention.

THE SCREENS: FINDINGS (none fixed; the dashboard unchanged)
  Judged against §4.7 by two review passes (populated; then every drawn
  state), each finding with the screenshot that shows it. Spot-checked by
  hand: F44-097, -098 (Verifications.tsx:159), -099 (its source), -116
  (manifest), -117. The rest are the reviews' labels, not re-verified one
  by one.
  F44-096 S2 VERIFIED  the screens harness drew no synthetic state (first
          run); fixed in the harness this batch (above).
  F44-097 S3 VERIFIED  postmortem: the embedding library's raw exception
          ("...pass it to the client (api_key=...)") shown, with a Retry
          that cannot succeed; the list's "embedding failed" gives no
          reason. postmortem--populated--*, postmortems--populated--*.
  F44-098 S3 VERIFIED  literal backticks in the investigation's
          Verification panel. investigation-*--populated--* (9).
  F44-099 S3 VERIFIED  "Culprit cannot yet re-run an investigation"
          beside a panel saying culprit verify does. The sentence is in
          the e2e seeds only (api/tests/data/investigations/, stale; no
          current code writes it): stale fixtures, not today's walk.
          investigation-partial/boundary--populated--*.
  F44-100 S3 VERIFIED  the root headline breaks mid-token at 390/768
          ("order-service-" / ">inventory-service").
  F44-101 S3 VERIFIED  the partial statement is colon-chained clauses.
  F44-102 S4 VERIFIED  copy names "Settings → Agents"; the nav has no
          Settings.
  F44-103 S4 VERIFIED/RISK  lime in the logo (I2); display-size mono; a
          violet "complete" badge.
  F44-104 S4 VERIFIED  the fault tree comes last, >1,000 px down at
          390/768; the symptom twice.
  F44-105 S4 VERIFIED  narration's inline evidence chips break reading.
  F44-106 S4 VERIFIED  "Reported by simulated."; the postmortem excerpt
          is its template headings.
  F44-107 S3 VERIFIED  services: ingest keys unheaded; classification
          twice; wrapping differs per card at 390.
  F44-108 S4 RISK      placeholders close to entered values.
  F44-109 S4 RISK      disabled primary buttons give no reason, dim labels.
  F44-110 S4 VERIFIED  create forms and badges built differently by page.
  F44-111 S4 VERIFIED  incidents: an empty detail pane; a doubled border.
  F44-112 S4 VERIFIED  the 404 page drops the navigation.
  F44-113 S4 VERIFIED  the login card moves when its error appears; the
          error is lower-case.
  F44-114 S4 RISK      small muted text that looks below AA (the in-page
          computation found none).
  F44-115 S4 RISK      mono metadata lower-case, not letter-spaced (I3).
  F44-116 S2 VERIFIED  investigation pages, overflowing: unbroken text
          escapes its panels over the sidebar; 719/527/375 px overflow at
          390/768/1440. investigation-*--overflowing--* (9).
  F44-117 S2 VERIFIED  incidents says "0 incidents ... there are none"
          while loading and beside "Couldn't load incidents."
  F44-118 S2 VERIFIED  investigations, error: "No agent is paired" when
          /api/agents failed. investigations--error--*.
  F44-119 S2 VERIFIED  a missing postmortem is "Couldn't load" with Try
          again and no way back. postmortem--empty--*.
  F44-120 S3 VERIFIED  every error state prints "Internal Server Error"
          and offers only Try again (7 routes x 3).
  F44-121 S2 VERIFIED  postmortems, services, investigations push 390/768
          off-screen (651, 526, 285, 160, 147 px).
  F44-122 S3 VERIFIED  long lists unbounded: services 102,539 px tall at
          390; postmortems no count (RISK: more than 20 dropped silently).
  F44-123 S3 VERIFIED/RISK  services and users say nothing when empty;
          services reports one of three failed calls.
  F44-124 S3 VERIFIED  a missing investigation looks like an error.
  F44-125 S4 RISK      narration items joined with no separator.
  F44-126 S4 VERIFIED  the empty-state graticule crosses its text.
  F44-127 S4 VERIFIED  postmortems' empty copy sends a user to Incidents.
  F44-128 S4 VERIFIED  "invalid username or password", the API's wording.
  What holds: plum, cream, violet for fills and selection, lime only on
  the root and culprit marks; Inter and JetBrains Mono; skeletons on every
  loading route but incidents; a contained error card on every data route,
  never a stack trace or JSON; no text below AA by the in-page computation;
  no script exception in any console. UNTESTED: motion, hover and focus
  (stills); the incident routes (no incident); contrast beyond the
  computation (opacity not folded in).

RISKS
  - scripts/render_captures.py (run by hand) accepts exits 0 and 1 only; a
    capture whose command now exits 3 would stop it.
  - A third-party import into cmd/ that links net is not held (decision 3
    holds the standard library only; cobra links net).
  - MCP cuts are positional, not by meaning (LIMITS); the bound counts one
    of the two copies.
  - LIMITS' Q28-era line that unknown fields in a section are ignored was
    wrong against the code (typed.go refuses them); marked superseded.
  - The screens' "never drawn" rule changed once after a run (30c942b): it
    is a rule of this batch, not an inherited gate, and the narrowed rule
    still fails the red run's 24.

LOCAL GATES before each push, one at a time, foreground: just lint 0;
  typecheck 5 x 0 errors; self-check (just self-check) "No divergences.
  1932 fact(s) compared across 798 subject(s)"; lint-imports 8 kept;
  cli-lint 0; cmd/culprit and internal/... go test ok; scripts tests for
  the workflow, the reference and the installer; api manifest tests 137
  passed. The fault library was not run locally.

CI (/ci)
  commit   30c942b4603a0202bb8b2085a8b31026c4605fb4
  run      47875088877  https://github.com/Josh-Heath123/Culprit/actions/runs/47875088877
  conclusion success: 20 jobs success (lint, typecheck, cli, test,
  migration-round-trip, self-check, kind-capture, e2e (none), e2e (stub),
  fault-library 1-4, build x5, narration-parity, gate); screens, publish,
  build / publish and deploy skipped, as on every pull request. The
  fault library's "The committed results are this run's": success in all
  four shards.
  PR #89 checks: 26 pass, 4 skipping (screens, publish, build / publish,
  deploy).
  Alerts: none (code scanning by pr=89, refs/pull/89/merge and /head, and
  on the repository; secret scanning: none).
  Tested: the merge result. origin/main is d88008d, already in the
  branch, so the branch's tree is the merge result's.
  The report's own commit is run again by /ci before the PR is marked
  ready.
```

## §6. Escalate to the architecture session when

Do not guess on any of these. Stop, add the question to §3 marked as blocking,
explain it in §5's run report, and stop.

- The plan's stated interface, data model or acceptance criterion turns out to be
  wrong or under-specified against the real code.
- Implementing a phase appears to require something on its own field-17 list.
- A gate can only be made green by weakening it — widening a `lint-imports`
  contract, adding a `# type: ignore`, skipping a test, widening a Postgres role.
- A decision of record would have to be reversed — `docs/DIAGNOSTIC_PLAN.md` §1
  (D1–D8), or one recorded in an earlier run report.
- Two intent sources disagree in a way the plan does not describe how to rank.
- Presenting, describing, screenshotting or recording the product would mean
  showing something that does not exist or does not work
  (`docs/PRODUCTISATION.md`, standard 3).
