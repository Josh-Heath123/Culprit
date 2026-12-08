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
| Current phase | **44, batch 6a — a safe first run** — `complete, awaiting review`. Every decision done, each red first; CI green on the merge result (§5). PR #90, ready for review. Q54 to Q56 raised, none blocking. |
| Previous phase | **44, batch 5 — the interface — merged as `6648538` (PR #89) and signed off 2026-12-07, subject to batch 6a's step 0.** Runs 47875088877 (the merge result) and 47878494110 (the report) green on every job; `main`'s push run 47899982749 did not start (GitHub, not the code); Q51 to Q53 ruled; F44-096 to F44-129 in the register. Recorded in `FIELD_READINESS_PLAN.md` §6, "Review of batch 5". |
| Deploy | **Paused, 2026-11-05 — Joshua's decision.** `culprit-vm` is taken offline: it had served an unpatched, pre-Phase-14 API publicly since August. From Phase 32.2, `deploy` runs only when started by hand. Phase 33 builds against a local control plane; "deploy must be green by Phase 33" (2026-09-12) is superseded (`DIAGNOSTIC_PLAN.md`, Phase 33, "Added 2026-11-05"). |
| Branch | `phase-44-b6a`, to be cut from `origin/main` = `6648538`. Its first commit is the review, signed: `git apply ../phase-44-b6a-review.patch`, then `git commit -F ../phase-44-b6a-review.txt` (`docs/FIELD_READINESS_PLAN.md`, `docs/HANDOFF.md`, `CLAUDE.md`). Scratch work goes to `../audit-44/`, never into the repository. Open a draft pull request and mark it ready when the run report is committed; if the run stops on a question, it stays a draft. Run `just lint`, the full typecheck and the self-check before every push, and the local gates one at a time, in the foreground. Do not stage `shared/uv.lock`. Do not run the fault library locally. |
| Blocking questions | None. |

---

## §3. Open questions

Unresolved items only. Numbering continues from the retired list, so a number
is never reused.

| # | Question | Raised | Blocks |
|---|---|---|---|
| Q54 | The deploy job copies neither `scripts/backup.sh` nor `scripts/restore.sh` to the VM, so the documented backup is not on the host it is for (INSTALL says so). Should deploy copy them, or INSTALL tell the operator to? | 2026-12-08, batch 6a, decision 5 | Nothing now (deploy is paused); the hosted VM's first upgrade. |
| Q55 | `GET /health` gives the version and commit without a credential, through Caddy at `/api/health`, as F44-069 asked. A version tells an attacker which advisories apply. Keep it public, or move the commit behind authentication? | 2026-12-08, batch 6a, decision 6 | Nothing. |
| Q56 | `test_compose_logging.py` and `test_compose_ports.py` leave out two compose files under `cli/testdata/` that culprit reads as input and nothing runs, with that reason named in the test. Is that exclusion right, or should a fixture also carry bounded logs? | 2026-12-08, batch 6a, decision 7 | Nothing. |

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
| 44, batch 5 | The interface | **complete** (PR #89, `6648538`) | **Signed off 2026-12-07** (architecture session), subject to batch 6a's step 0: runs 47875088877 (the merge result) and 47878494110 (the report) green on every job; every commit Verified; four mutations of its own red and one survivor (F44-129); `main`'s push run 47899982749 did not start (GitHub's, attributed). Q51 to Q53 ruled. Recorded in `FIELD_READINESS_PLAN.md` §6. |
| 44, batch 6a | A safe first run | **complete, awaiting review** (PR #90) | Run 2026-12-07 to 08: step 0 (main's run 47916850353 started by hand, green; #81 merged under Q51); decisions 2 to 9, one commit each, every new test or gate red first; the fault library unchanged; CI green on the merge result (§5). Q54 to Q56 raised, none blocking. |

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
Phase:        44, batch 6a — a safe first run (FIELD_READINESS_PLAN.md §6)
Branch:       phase-44-b6a, cut from origin/main = 6648538. 6418485 the review
              (../phase-44-b6a-review.patch, .txt; git apply --check clean;
              signed), then step 0's merge and one commit per decision.
              PR #90, a draft until this report is committed.
Run:          2026-12-07 to 2026-12-08, by the owner's instruction (the brief).
Status:       EVERY DECISION DONE. Each new test or gate shown red first by
              the case its decision names. The dashboard's code and look
              unchanged (decision 9 changes test data only). The fault
              library's results.json unchanged ("The committed results are
              this run's" success in all four shards of every CI run); not run
              locally. No migration, no new dependency beyond step 0. Nothing
              published, released or deployed; the ruleset untouched;
              shared/uv.lock never staged. Every commit signed (G).

STEP 0
  Main's push run on 6648538 never started (a GitHub startup failure).
  Started by hand: gh workflow run ci-cd.yml --ref main, deploy and screens
  false: run 47916850353, success on every job; publish, build / publish,
  deploy and screens skipped.
  Dependabot: #81 (Caddy 2.11.7 -> 2.11.9) merged as 8c4ec2d under Q51.
    go.sum conflicted on otel only; main's 1.47 lines kept. go mod verify
    and go mod tidy -diff clean. go-jose's replace removed (2.11.9's graph
    chooses a version at or above it); x/net's stays (v0.62.0 over the
    graph's v0.60.0).
    The pin test became test_the_graph_is_caddy_and_its_standard_modules:
    module caddy, Caddy at whatever go.mod requires with go.sum holding it,
    main.go importing exactly time/tzdata, caddy/cmd, modules/standard.
    New: test_every_replace_raises_a_version_the_graph_would_choose.
    Red: the old test on the merge; the new one with go-jose's replace
    still in; a v2.11.8 mutation. The read-only build reports v2.11.9.
    No other Dependabot pull request was open.
  /ci before decision 2: run 47918270148 on 8c4ec2d (the merge result;
  origin/main = 6648538): 20 success, 4 skipped; PR #90 26 pass, 4
  skipping; the five alert queries empty; fault library unchanged.

DECISIONS (one commit each; red evidence in ../audit-44/b6a/)
  2. Q53 (1391451). validatePolicy refuses an invariant whose subject ends
     in "*", naming the entry; exit 2 (VERIFIED on the binary). MANIFEST,
     LIMITS and UPGRADING say so. Red: TestAnInvariantNamesOneSubject, "an
     invariant naming a pattern was accepted, and would check nothing".
  3. F44-129 (43568c7). TestEveryBoundIsHeldToTheByte sweeps over 1,000
     bounds, from the smallest that can hold an answer to 50 past the
     whole. bound.go unchanged: it holds. Red, by mutation at bound.go:106:
     "over <= 1" -> "a bound of 543 bytes let through an answer of 544";
     "over <= 200" -> 518 let through 571.
  4. F44-016 (46956e6). cli-build writes bin/culprit$(go env GOEXE).
     INSTALL, GUIDE and README say Windows needs Git Bash;
     scripts/tests/test_cli_build.py holds both. Red: "cli-build writes
     bin/culprit: on Windows that has no .exe", and "docs/INSTALL.md does
     not say Windows needs Git Bash". The stale culprit.exe this fixes was
     met in this run (decision 2's "before"). Launching from PowerShell is
     UNTESTED: running PowerShell was refused here.
  5. F44-017, -072 (5ef70f5 red, 665bd2e fix). New CI job backup-restore
     (scripts/check_backup_restore.py, gate needs it): the prod compose's
     Postgres as two projects; the original migrated and seeded (the round
     trip's rows, readings and raw_events hypertables, a user); UPGRADING's
     own bash blocks run as written; every table's count and md5 and all
     369 grants compared. Red in CI, run 47923540521: "scripts/backup.sh:
     Permission denied" (exit 126; it was never executable). Locally,
     following the old prose (migrate first): psql exit 0 with 188 ERRORs
     and 9 of 34 tables lost. Fixed: backup.sh dumps the roles first and is
     executable; new scripts/restore.sh refuses a non-empty database, wraps
     Timescale's pre/post restore, one transaction, ON_ERROR_STOP. Mutation
     without the roles: red ("role "ingestion-writer" does not exist").
     Green in CI, run 47927317988: "34 table(s), 30 row(s), 369 grant(s)".
     UPGRADING's backup and restore rewritten with today's tables; INSTALL's
     upgrade takes a backup first.
  6. F44-069 (51f3635; e91b37b). `culprit --version` says "0.1.0 (commit
     <12 hex>, clean tree)", "uncommitted changes", or "commit unknown:
     built without version control information". GET /health gives
     status, version (VERSION) and commit (CULPRIT_COMMIT, set at image
     build from github.sha; "unknown" if unset). A new e2e step compares
     the quickstart API's commit with git rev-parse HEAD. Red: "culprit
     version dev"; /health 404. e91b37b: the self-check before the push
     found CULPRIT_COMMIT read and not in api/.env.example (degrades); now
     described.
  7. F44-071 (53930b4). Every service in every compose file this repository
     runs logs to json-file, 3 x 10 MB (an x-logging anchor per base file,
     37 services in 6 files; the two overrides inherit it).
     scripts/tests/test_compose_logging.py finds compose files by name. Red:
     all 8 run files. LIMITS says what the control plane logs (stdout only;
     the API's one line per request and what it holds) and where.
  8. Four fixes (dd73dc9), each red first:
     - F44-085: scripts/tests/test_compose_ports.py over every published
       port; red on infra/docker-compose.yml's six (every interface); now
       127.0.0.1. Exceptions, each with its reason in the test: the
       frontend in prod (80, 443) and in the quickstart (the agent's
       containers reach it through the bridge gateway).
     - F44-086: CI's own keys checked first (workflows, justfile, conftest;
       all >= 32 bytes). Then app/auth/config.py refuses a key under 32
       bytes, by length, without echoing it. Red: "DID NOT RAISE" for the
       24-byte placeholder and for 31 bytes. api suite 571 passed.
     - F44-088: setcap cap_net_bind_service in the Caddy build stage (COPY
       --from keeps it: shown on a probe image); the final stage runs as
       user caddy, owning /data and /config. Red: "the final stage never
       leaves root". The built image: uid 101, 200 on 80, 200 on 443 with
       its certificates written as 101. A new e2e step shows it serving as
       non-root in CI. UPGRADING gives the one chown a root-owned volume
       from an earlier image needs: UNTESTED (the local Docker engine
       stopped answering before that check; a volume experiment was also
       refused by the permission classifier).
     - F44-092: curlimages/curl:8.23.0@sha256:3fb7e13e... (the digest
       latest pointed at). Red: "curlimages/curl:latest is not pinned by
       digest". Dependabot reads no image in a justfile: LIMITS says it is
       moved by hand. The password line stays (Q41).
  9. F44-099 (41a4d99). The 8 seeds' "Culprit cannot yet re-run an
     investigation after a change" replaced, byte for byte, by what
     isolate.go writes: "no change has been verified against this
     investigation". api/tests/test_investigation_seeds.py reads the
     sentence from isolate.go. Red: all 8 seeds.

FOUND ON THE WAY (raised in §3)
  - Q54: the deploy job copies neither backup.sh nor restore.sh to the VM;
    INSTALL says so. Deploy is paused.
  - Q55: GET /health gives the version and commit without a credential,
    through Caddy at /api/health (F44-069 asked for it there).
  - Q56: test_compose_logging and test_compose_ports leave out two
    cli/testdata compose files that culprit reads as input and nothing
    runs. Named in the test with that reason.

RISKS
  - A runtime that drops cap_net_bind_service (cap_drop: ALL, restricted
    Kubernetes profiles) leaves Caddy unable to bind 80/443 (LIMITS).
  - The JWT rule is by length: a long, guessable key passes.
  - The curl pin goes stale silently; no scanner reads it.
  - backup-restore proves the documented commands on Linux, against the
    prod compose's Postgres; a backup from a stack upgraded mid-dump is not
    covered.
  - Log rotation loses the oldest lines past ~30 MB per container.

LOCAL GATES before each push, one at a time, foreground: just lint 0; just
  typecheck 0 and frontend tsc -b 0; self-check (just self-check) "No
  divergences. 1939 fact(s) compared across 800 subject(s)"; scripts tests
  858 passed, 6 skipped; api tests 571 passed; the decisions' own Go
  tests ok. The fault library was not run locally.

CI (/ci)
  commit   abf1c9a9e8c2e019c22225776f7e82c0f26e474c
  run      48017119422  https://github.com/Josh-Heath123/Culprit/actions/runs/48017119422
  conclusion success: 21 jobs success (lint, typecheck, cli, test,
  migration-round-trip, backup-restore, self-check, kind-capture, e2e
  (none), e2e (stub), fault-library 1-4, build x5, narration-parity, gate);
  screens, publish, build / publish and deploy skipped, as on every pull
  request. The fault library's "The committed results are this run's":
  success in all four shards.
  New steps, read from the log: GET /api/health {"status":"ok",
  "version":"0.1.0","commit":"e779515c..."}, the merge commit the job
  checked out; Caddy uid 101, CapPrm and CapEff 0x400
  (cap_net_bind_service only), GET / the dashboard's page; "Backup round
  trip clean: 34 table(s), 30 row(s) and the grants."
  PR #90 checks: 27 pass, 4 skipping (screens, publish, build / publish,
  deploy).
  Alerts: none (code scanning by pr=90, refs/pull/90/merge and /head, and
  on the repository; secret scanning: none).
  Tested: the merge result. origin/main is 6648538, already in the
  branch.
  Red runs on the way, each by this branch and fixed in its own commit:
  47923540521 (decision 5: backup.sh not executable, and a hand-built
  subject), 47936466931 (the new e2e steps asked 127.0.0.1, which the
  quickstart's Caddy answers with an empty 200; README and GUIDE figures)
  and 48015041441 (one GUIDE figure: 702 unverifiable, not 700).
  The self-check's figures differ by platform: 1,939 facts and 800
  subjects on this Windows working copy, 1,941 and 801 in CI; the
  documents quote CI's, which is what check_readme holds them to.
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
