<!--
SPDX-FileCopyrightText: 2026 Joshua Heath
SPDX-License-Identifier: AGPL-3.0-only
-->

# The field-trial runbook

How to run Culprit against a project you do not control, without changing
it, and how to record and disclose what it finds (F44-019, Phase 44 batch
6b). Every command below is run by CI, as written, against a vendored
third-party project (`cli/testdata/fixtures/third-party/flask-tutorial/`),
and the run fails if anything is written into that project
(`scripts/check_field_trial.py`, the `field-trial` job).

## The rules

- **Development and CI mode only.** `culprit intent` and `culprit check`,
  on your machine or in a workflow of your own fork. No `probe`, `diagnose`,
  `verify`, `agent`, `mcp` or `env capture` against anything you do not run
  yourself, and no control plane: nothing is uploaded.
- **The project's code is never run.** The Python extractor runs with
  `--no-import`, which reads the source without importing it. Without it, the
  extractor imports the application, and that runs the project's own code,
  which may write, connect or send anything (F44-003).
- **Nothing is written into the project.** `culprit.yaml`, every output and
  the state directory live outside it, under `$TRIAL`. After every step,
  `git status --porcelain --ignored` in the clone prints nothing; if it
  prints anything, stop: that is a finding against Culprit.
- **The clone is pinned to a commit,** and both commits, the target's and
  Culprit's, go into every record.
- **Stop** at any write to the project, any network call from `culprit
  check` (it makes none), or any credential-shaped value in an output.

In a fork's CI the same commands run in the fork's own workflow; never open
a pull request to the project to run them, and upload SARIF only to the
fork.

## 1. Your values

Set these in the shell you run the trial from. `TRIAL` must not be inside
`TARGET`.

```bash
export CULPRIT_HOME=~/src/culprit                # your clone of Culprit, built with `just cli-build`
export PATH="$CULPRIT_HOME/cli/bin:$PATH"
export TARGET_URL=https://github.com/OWNER/PROJECT.git
export TARGET_COMMIT=0000000000000000000000000000000000000000   # the commit under trial
export TARGET=~/trial/PROJECT/target              # the clone
export TRIAL=~/trial/PROJECT/records              # everything Culprit writes
export COMPONENT=PROJECT                          # the component's name in the records
```

## 2. Clone the project, pinned

```bash
git clone --no-checkout "$TARGET_URL" "$TARGET"
git -C "$TARGET" -c advice.detachedHead=false checkout --detach "$TARGET_COMMIT"
test -z "$(git -C "$TARGET" status --porcelain --ignored -- .)"
```

## 3. Record what runs

```bash
mkdir -p "$TRIAL/state"
git -C "$CULPRIT_HOME" rev-parse HEAD > "$TRIAL/culprit-commit.txt"
culprit --version > "$TRIAL/culprit-version.txt"
git -C "$TARGET" rev-parse HEAD > "$TRIAL/target-commit.txt"
export CULPRIT_STATE_DIR="$TRIAL/state"
export PYTHONDONTWRITEBYTECODE=1
test -z "$(git -C "$TARGET" status --porcelain --ignored -- .)"
```

## 4. Describe the project, from outside it

`culprit.yaml` goes under `$TRIAL`. A component's `root` is read relative to
the `culprit.yaml`, so it is written as a relative path to the clone. An
extractor's command is run as written, with no variable expanded, so the
extractor's path is written in full (`pwd -W` gives Git Bash's Windows form).
This one reads a Python project; for another language, name its extractor
the same way (`docs/EXTRACTOR_PROTOCOL.md`), and keep any that can run the
project's code off.

```bash
ROOT=$(realpath --relative-to="$TRIAL" "$TARGET")
EXTRACTOR=$(cd "$CULPRIT_HOME/extractors/python" && { pwd -W 2>/dev/null || pwd; })
cat > "$TRIAL/culprit.yaml" <<EOF
version: 1
components:
  - name: $COMPONENT
    kind: service
extract:
  extractors:
    - name: python
      command: ["uv", "run", "--project", "$EXTRACTOR", "culprit-extract-python", "--no-import"]
  components:
    $COMPONENT: { root: "$ROOT", extractors: [python] }
EOF
test -z "$(git -C "$TARGET" status --porcelain --ignored -- .)"
```

## 5. Run

`culprit check` exits 1 when it finds something and 3 when nothing could be
checked; both are results to record. Only 2, "could not run", stops the
trial.

```bash
culprit intent -f "$TRIAL/culprit.yaml" > "$TRIAL/intent.txt"
culprit intent -f "$TRIAL/culprit.yaml" --format json > "$TRIAL/intent.json"
test -z "$(git -C "$TARGET" status --porcelain --ignored -- .)"
culprit check -f "$TRIAL/culprit.yaml" --unverifiable > "$TRIAL/check.txt" || [ $? -ne 2 ]
culprit check -f "$TRIAL/culprit.yaml" --unverifiable --format json -o "$TRIAL/check.json" || [ $? -ne 2 ]
test -z "$(git -C "$TARGET" status --porcelain --ignored -- .)"
```

## 6. Confirm each finding

A divergence is a claim that two sources disagree. It is confirmed only by
reading both sources in the target at the pinned commit and, where the
project's maintainers can be asked, by them. Read `check.txt`; for each
divergence, open both lines it names. Record it as:

- **confirmed**, a real disagreement, with the evidence (the two lines, an
  issue, or a reproduction you ran on your own machine);
- **false positive**, with why: which extractor misread what; that is a
  finding against Culprit;
- **undecided**, with what would settle it.

Every "Not checked" line is recorded too: it is what the trial could not
see.

## 7. The record

One file per finding, kept with the trial's outputs, never in this
repository:

```text
target:          <repository URL>
target commit:   <the contents of target-commit.txt>
culprit commit:  <the contents of culprit-commit.txt>
subject:         <the divergence's subject, as check printed it>
kind, severity:  <as check printed them>
source 1:        <file>:<line>, what it says
source 2:        <file>:<line>, what it says
judgement:       confirmed | false positive | undecided
why:             <the evidence, or what the extractor misread>
told:            <who was told, how, and when; or "not yet">
```

## 8. Keeping and disclosing it

The owner decided this on 2026-11-23:

- **Records are private.** They are kept outside the public repository,
  with the trial's outputs, and never committed here. A record may hold a
  configuration key's name; it never holds a configuration value from the
  target.
- **The project is told first.** A security issue goes through the
  project's private vulnerability reporting, or the contact its
  `SECURITY.md` names; any other bug as an ordinary issue on the project.
- **Nothing is published before the project has been told,** and nothing
  ever quotes the target's configuration values.
- A confirmed finding counts toward README's accuracy figures only if the
  owner decides so.

## After the trial

`git status --porcelain --ignored` in the clone is still empty. Delete the
clone when the records are written; `$TRIAL` holds everything the trial
made.
