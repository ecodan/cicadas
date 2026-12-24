---
summary: "Eight partitions built strictly one after another on a linear plan with no declared DAG: config, driver, policy, approval, skill, eval assets, verification, eval run. The driver chain owns the shared headless.py and rubric files one writer at a time. Eval assets (fixture, scenarios, labels, synthetic sets, Gavel config, judges) are built after the skill partition against the real CLI. Late fixes found by the eval run go on a new fix/ branch from the initiative branch. Initiative PR only; every partition carries machine-checkable acceptance criteria."
phase: "approach"
when_to_load:
  - "When starting registered feature branches or reviewing partition scope, sequencing, and dependencies."
  - "When deciding what work can proceed in parallel and what must wait."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts/ (headless*.py, run_state.py, spec_hash.py, review_policy.py, rubric.py; kickoff, create_lifecycle, emit_event, get_events, check, status, validate_skill, command_registry)"
  - "src/cicadas/emergence/, src/cicadas/headless/, src/cicadas/rubrics/, src/cicadas/templates/"
  - "tests/test_headless_*.py, tests/headless_support.py; evals/headless/"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Complete; awaiting Builder review"
---

# Approach: headless-cicadas

## Progress

- [x] Strategy
- [x] Partitions (Feature Branches)
- [x] Sequencing
- [x] Migrations & Compat
- [x] Risks & Mitigations
- [x] Alternatives Considered

## Strategy

Partitions are built one at a time, in order, each merged into `initiative/headless-cicadas` before the
next starts. There is no partitions DAG, no parallel worktrees and no cross-branch coordination to
manage (the Builder chose this for simplicity).

- **Order:** config, driver, policy, approval, skill, eval assets, verification, eval run.
- **Why this order:** the driver chain (1 to 4) builds the CLI; skill text (5) depends on the driver's
  step names; the eval assets (6) are written against the finished CLI, so adapters call the real
  commands and there is no stub; verification (7) closes the code and doc work and validates the eval
  fixtures with the CLI's own validators; the eval run (8) is the only step that spends model budget.
- **Shared files** (`headless.py`, `run_state.py`, the rubric files) have one writer at a time, so there
  are no merge conflicts to plan around.
- **Late fixes:** a defect in an earlier partition found by the eval run is fixed on a new
  `fix/headless-{topic}` branch from the initiative branch (the earlier feature branches are already
  merged and removed), then the affected evals re-run.

Each partition is independently reviewable and leaves the repo green: every merge passes the existing
test suite and lint, and interactive Cicadas is unchanged at every merge point. Only the initiative PR is
used (`lifecycle.json`: initiative PR only); feature branches merge into the initiative branch directly.

Context reset rule: at the start of each partition, reload `canon/summary.md`, this file's front matter
and the current partition section, the `tasks.md` front matter and the partition's tasks, and only the
`tech-design.md` ADRs the partition names.

## Partitions (Feature Branches)

### Partition 1: Config and presets → `feat/headless-config`
**Modules**: `src/cicadas/scripts/headless_config.py`, `src/cicadas/scripts/headless.py` (dispatcher and
`configure` only), `src/cicadas/scripts/command_registry.py`, `src/cicadas/scripts/create_lifecycle.py`,
`src/cicadas/scripts/emit_event.py`, `src/cicadas/scripts/get_events.py`
**Scope**: Preset key table and validation on the merged config; `headless configure`; the `headless`
command registered with an argument-parsing skeleton the later partitions fill in; `create-lifecycle`
refuses to rebuild in headless mode; events fall back to `drafts/{name}/` before kickoff;
`headless.*` event types; approver resolution helper (`resolve_approvers`); policy and environment
settings loader skeleton.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py headless configure demo headless=true build_type=tweak`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] `headless configure demo build_type=nonsense` exits 1 and prints `[ERR]` naming the key and allowed values
- [ ] Keys set in two separate calls (`headless=true`, then `pace=all`) validate against the merged config; a conflicting pair is rejected
- [ ] `headless configure demo approved_status=x` (a policy-owned key) exits 1 naming the policy file
- [ ] `create-lifecycle demo` with an existing `lifecycle.json` and `headless=true` exits 1 and leaves the file byte-identical; without `headless` it behaves exactly as before
- [ ] `emit-event --initiative demo` with only `drafts/demo/` present writes `drafts/demo/events.jsonl` and does not create `active/demo/`; with `active/demo/` present it writes there as before
- [ ] `get-events --initiative demo` reads from whichever folder holds the log
- [ ] After `kickoff demo` the draft event log appears in `active/demo/events.jsonl` followed by `initiative.kicked_off`
- [ ] `resolve_approvers` returns the policy list when present, else the global config list, else none; `CICADAS_GLOBAL_CONFIG` overrides the path
- [ ] Existing `tests/` pass unchanged

#### Implementation Steps
1. Write `headless_config.py` (key table, enum validation, merged-config cross-key rules, policy-key refusal, approver resolution).
2. Add `headless.py` dispatcher with `configure` and stubs that exit 1 with `not_implemented` for the other subcommands.
3. Register `headless` in `command_registry.py`; add `create_lifecycle` guard.
4. Add draft-folder fallback to `emit_event.py` and `get_events.py`; tests that existing flows are unchanged.
5. Unit tests in `tests/test_headless_config.py`, `tests/test_headless_events.py`.

### Partition 2: Run state and driver → `feat/headless-driver`
**Modules**: `src/cicadas/scripts/run_state.py`, `src/cicadas/scripts/spec_hash.py`,
`src/cicadas/scripts/rubric.py`, `src/cicadas/scripts/headless.py` (`start`, `next`, `check`, `scope`,
`verify`), `src/cicadas/rubrics/` (structure and deterministic criteria for all 12 rubrics)
**Scope**: `run.json` schema, atomic writes, lock, transitions and per-command exit codes; spec-set
hash; plan construction per build type and profile; the `intake` plan step with `intake.json` and its
rubric (a failed blocking criterion ends the run `blocked`); freeze detection by hash (`frozen_hash`);
`start`, `next`, `check`, `scope`, `verify`; step commits; rubric loader and the ten
built-in deterministic checks wired into `check`; rubric files with deterministic criteria and empty
judged-criteria sections that partition 5 fills in.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py headless start demo --json`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] `start` with a missing required preset exits 1 and names the key and the `configure` command
- [ ] `start` with a missing or unreadable `requirements` path exits 1
- [ ] `check` on the `intake` step exits 20 and writes `questions.md` when `intake.json` has a failed blocking criterion, exits 3 when `intake.json` is missing or malformed, and advances when every blocking criterion passes
- [ ] While `needs_review`, `check`, `next` and `decide` exit 1 with `spec_frozen_modified` if a hashed file changed since `frozen_hash` was stored
- [ ] A second `start` on a live run exits 1; `--restart` works only on a `failed` run and keeps the old state as `run.failed.1.json`
- [ ] `next` returns the plan's steps in order for each of: initiative/product, initiative/technical, initiative/mixed, tweak, bug, and a `scope` step first for `auto`
- [ ] `check` exits 3 with criterion ids when a document has incomplete Progress, an empty required section or an unfilled placeholder, and advances on a clean document
- [ ] After 3 failed checks on one step, the run is `needs_review` with reason `check_retries_exhausted` (exit 10)
- [ ] `spec_hash.compute` is stable across CRLF/LF and changes when any hashed file, including `decisions.md`, changes, and does not change when `run.json` or `feedback/` changes
- [ ] `verify` returns 0, 10, 20 and 1 for the corresponding fixture `run.json` states, and 1 when a document fails `check` on an approved run
- [ ] `verify` exits 1 with `run_incomplete` for runs in `configured`, `drafting`, `drafted`, `revising`, `approved` (not kicked off) and `abandoned`
- [ ] Changing the requirements source after `start` makes `check` fail with `source_changed` (exit 3) and makes `decide` escalate with the same reason
- [ ] After a blocked intake, `resume` with `answers.md` re-issues the `intake` step with the answers as an input, and the run proceeds once `intake.json` passes
- [ ] The partition fallback parser reads this repo's own `approach.md` (no DAG block) and returns the eight partitions with their modules
- [ ] Each accepted step creates one commit `headless({name}): {step}` touching only the run folder; `commit=false` skips it; a dirty index exits 1 with `git_dirty`
- [ ] Corrupt `run.json` makes every command exit 1 and never 0
- [ ] 90%+ line coverage on `run_state.py`, `spec_hash.py`, `rubric.py`

#### Implementation Steps
1. `run_state.py`: dataclass, validation, atomic save, flock, transition table from ADR-1, `record_failure_best_effort`.
2. `spec_hash.py` with the document table from ADR-3 and normalization.
3. `rubric.py`: loader, block validator, ten deterministic checks, runner; write the 12 rubric files (11 document types plus `requirements-intake`) with deterministic criteria.
4. `headless.py`: `start` (presets, source read, plan, run.json, lock), `next`, `check` (including the `intake` step and freeze detection), `scope`, `verify`; persistence helper.
5. Unit tests per module; mock-agent smoke test of `start → next → check` for one type.

### Partition 3: Review and policy → `feat/headless-policy`
**Modules**: `src/cicadas/scripts/review_policy.py`, `src/cicadas/scripts/headless.py` (`decide`,
`escalate`, `acceptance-hashes`, `next --role reviewer`), `src/cicadas/scripts/check.py`
(`modules_overlap` extraction only), `src/cicadas/templates/` (`decisions.md`,
`consistency-findings.md`, `review-policy.json`)
**Scope**: Verdict schema validation; fact extraction from the specs; deterministic `decide` with all
reason codes; sampling; `escalate_all`/`enforce` and acceptance verification; `escalate` (including
`--blocked` and `--abandon`) with `escalation.md`/`questions.md`; `acceptance-hashes`; templates.
**Dependencies**: Requires Partition 2

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py headless decide demo --evaluate-only --json`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] `decide` exits 1 with `malformed_verdict` on a `spec-review.json` that fails schema validation, and escalates (exit 10) with `missing_verdict` or `stale_verdict` when the verdict is absent or its hash differs
- [ ] Each reason code in `operator-experience.md` has a unit test whose fixture produces exactly that code
- [ ] A reviewer finding with category `migration` escalates even when `tech-design.md` declares none (`hidden migration`)
- [ ] The same inputs produce byte-identical `--json` output across 100 runs; no clock or randomness is read
- [ ] `escalate_all` escalates a passing fixture with `policy escalates all runs`
- [ ] `enforce` with a missing, stale (any of the three hashes) or failing `acceptance` record escalates with `auto-approval not accepted for this policy, skill and Cicadas version`
- [ ] A passing tweak and a passing bug fixture are not escalated for lacking `consistency-findings.md` or `approach.md`
- [ ] A run that already escalated returns `previously_escalated` even for a `PASS`
- [ ] `escalate --blocked` writes `questions.md` and exits 20; `escalate` writes `escalation.md` with every reason and exits 10; the spec set is frozen (`check` refuses spec changes)
- [ ] `acceptance-hashes --json` prints three `sha256:` hashes and changes when `emergence/`, `rubrics/`, `headless/`, `templates/`, `SKILL.md`, the engine scripts, or policy fields other than `mode` and `acceptance` change
- [ ] `check.py` behavior and output are unchanged (existing tests pass)

#### Implementation Steps
1. `review_policy.py`: policy and verdict loaders and validators, `Facts` extraction, `Decision`, sampling, acceptance check.
2. Extract `modules_overlap` from `check.py`; add tests.
3. `decide`, `escalate` (three modes), `next --role reviewer`, `acceptance-hashes` in `headless.py`.
4. Templates; template regression test that parsers still match the template headings.
5. Exhaustive unit tests; table-driven test over all reason codes.

### Partition 4: Approval gate and resume → `feat/headless-approval`
**Modules**: `src/cicadas/scripts/kickoff.py`, `src/cicadas/scripts/status.py`,
`src/cicadas/scripts/archive.py`, `src/cicadas/scripts/run_state.py` (`approval_required`,
`approval_valid`), `src/cicadas/scripts/headless.py` (`approve`, `resume`, auto-path kickoff call)
**Scope**: The fail-closed approval guard in `kickoff` (ADR-5); `approve` with `--by` and allowlist;
`resume` for feedback and blocked answers; the auto path (`decide` records approval and runs
`kickoff`); `Headless:` status line; archive keeps run artifacts.
**Dependencies**: Requires Partition 3

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py headless approve demo --by approver-1 --json`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] `kickoff demo --intent x` with `run.json` present and no approval exits 1 with `approval_required`, and nothing is moved, registered or branched
- [ ] Hash mismatch exits 1 naming both hashes; unreadable `run.json` exits 1 with `state_unreadable`
- [ ] Deleting `run.json` does not bypass the gate when `headless: true`, `CICADAS_REQUIRE_APPROVAL=1` or policy `gate_all_kickoffs: true` is set
- [ ] Auto path: `decide` on a passing `enforce` fixture records `approval.path == "auto"`, kickoff runs, exit 0
- [ ] `approve` with an allowlist configured and no `--by`, or an unlisted `--by`, exits 1 with `approver not allowed`; with no allowlist `--by` is optional
- [ ] `approve` after `needs_review` records the current hash; editing any hashed file afterward makes `kickoff` refuse
- [ ] `resume` after feedback writes `feedback/round-N/`, never overwriting earlier rounds, moves to `revising`, exits 0; a subsequent `decide` escalates with `previously_escalated`
- [ ] `resume` after blocked with `answers.md` continues drafting; without it exits 20 and changes no state
- [ ] A non-headless `kickoff` (no run.json, flag, env or policy switch) behaves exactly as today; existing kickoff tests pass
- [ ] `status` shows `Headless: {phase} ({outcome})` only for headless runs; `archive` preserves `run.json`, `decisions.md`, `spec-review.json`, `consistency-findings.md`
- [ ] `get-events` returns the documented `headless.*` sequence for the auto, escalate-then-approve and blocked paths

#### Implementation Steps
1. `approval_required` and the guard in `kickoff.py`; `sys.exit(1)` only on the headless refusal paths.
2. `approve`, `resume`, auto-path wiring in `headless.py`.
3. `status.py` line; `archive.py` verification (change only if artifacts are dropped).
4. Tests: gate bypass attempts, hash mismatch, each resume mode, non-headless regression.

### Partition 5: Skill integration → `feat/headless-skill`
**Modules**: `src/cicadas/emergence/` (markers on every module; new `spec-review.md`),
`src/cicadas/headless/HEADLESS.md`, `src/cicadas/rubrics/` (judged criteria),
`src/cicadas/SKILL.md`, `src/cicadas/scripts/validate_skill.py`
**Scope**: `[Builder gate: id]` markers at every interaction point; `HEADLESS.md` with the "never ask"
rule, the driver loop, the marker table and the trust-boundary statement; `spec-review.md` including
the finding-category rules the policy depends on; judged criteria for every rubric; SKILL.md
references; `validate-skill` checks for markers, the marker map and rubric validity.
**Dependencies**: Requires Partition 4

#### Artifact Type
library

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py validate-skill src/cicadas`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] `validate-skill` fails on a fixture module containing a marker with no row in `HEADLESS.md`, and on a `HEADLESS.md` row whose id no module uses
- [ ] `validate-skill` passes on the shipped skill
- [ ] Every interaction point in the inventory (tech-design) carries a marker; the diff of each emergence module versus `master` contains only marker insertions
- [ ] Every document type has a rubric whose JSON block parses and includes at least one judged criterion; `validate-skill` fails when a rubric is missing or malformed
- [ ] `spec-review.md` has Role, Process, Algorithm and Report sections and states that findings carry `category`, `criterion` and `file`
- [ ] `HEADLESS.md` states the rule "never ask" in its first lines and names the orchestrator-runs-approve recommendation

#### Implementation Steps
1. Inventory and tag interaction points across `emergence/*.md` and `SKILL.md`.
2. Write `HEADLESS.md` with the marker table.
3. Write `spec-review.md`; fill in judged criteria and prompts across rubrics.
4. Extend `validate_skill.py`; tests with fixture skills.
5. Update SKILL.md command reference for `headless`.

### Partition 6: Eval assets → `feat/headless-eval-assets`
**Modules**: `evals/headless/`, `.cicadas/config.json` (`scan_exclude_paths` entry only)
**Scope**: Everything for the evals except running them: the pinned fixture repo; 24 scenarios and gold
label files covering every build type, profile, `auto` sizing, a tweak that must become an initiative,
a blocked case, clean cases and planted defects; Eval 2 synthetic artifact sets with gold decisions and
near-miss pairs around every threshold; Gavel config and scenario generators; `run_scenario.py` and
`run_decide.py` adapters; Eval 1 judges (content
completeness against gold labels, rubric conformance, type accuracy); the Eval 2 rubric judge; the
hand-labeled judge-validation sample; `run_evals.py` with gates and the acceptance writer; a reference
policy file; a README for consumers.
**Dependencies**: Requires Partition 5 (built against the real CLI; the contracts in `tech-design.md` are frozen)

#### Artifact Type
cli

#### How to Run
- start: `python evals/headless/run_evals.py --dry-run`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] The scenario set validates against its schema: 24 scenarios, at least two per supported type, every planted-defect category present, at least 6 gold escalate-or-blocked and at least 10 gold auto-approve
- [ ] Every scenario has a requirements source and a labels file with build type, expected requirements, expected decisions, expected outcome and expected reason codes
- [ ] The Eval 2 set contains, for each threshold in the policy, a pair just below and just above it, plus the adversarial cases (PASS over a planted defect, stale hash, missing inputs, directive text)
- [ ] `run_evals.py --dry-run` runs both evals end to end against the real CLI with canned agent and judge outputs and reproduces a stored report byte for byte
- [ ] `run_scenario.py` runs one scenario inside a temp copy of the fixture repo and prints exactly one JSON object with artifact contents and exit codes
- [ ] The judge-validation sample has at least 30 hand-labeled matches across at least 6 scenarios
- [ ] `run_evals.py` writes an `acceptance` block whose hashes equal `headless acceptance-hashes` output when run against the real CLI
- [ ] The directory is excluded from `scan_repo` and absent from any packaged skill output; Gavel is pinned and installed only from `evals/headless/pyproject.toml`

#### Implementation Steps
1. Spike: read Gavel's config schemas and run one scenario through `ScriptInputProcessor` against the real CLI.
2. Author the fixture repo and its pinned snapshot.
3. Write scenarios and labels; write Eval 2 synthetic sets.
4. Write adapters, judges and `run_evals.py`; build the judge-validation sample.
5. Add the contract-validation hook that partition 7 consumes; document the harness.

### Partition 7: Verification and docs → `feat/headless-verification`
**Modules**: `tests/test_headless_e2e.py`, `tests/test_headless_contract.py`,
`tests/test_headless_interactive.py`, `tests/headless_support.py`, `README.md`,
`src/cicadas/README.md`, `CLAUDE.md`, `HOW-TO.md`
**Scope**: `FakeAgent` and `FakeReviewer`; end-to-end tests for every exit code and every build type;
interactive regression tests pinning module text and prompts; the contract test that validates the eval
fixtures with the CLI's own validators; the agent-in-the-loop "no question" check as an opt-in test;
documentation updates.
**Dependencies**: Requires Partition 6

#### Artifact Type
library

#### How to Run
- start: `uv run pytest tests/test_headless_e2e.py tests/test_headless_contract.py tests/test_headless_interactive.py`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] The e2e suite reaches exits 0, 10, 20 and 1 for each of product, technical and mixed initiatives, tweak and bug (20 cases)
- [ ] The e2e suite includes escalate → feedback → resume → approve → kickoff and blocked → answers → resume
- [ ] The interactive regression test fails if any emergence module differs from the baseline by more than marker insertions
- [ ] The contract test fails when a fixture in `evals/headless/` violates the `spec-review.json`, `review-policy.json` or `decisions.md` validators
- [ ] `uv run pytest` passes in full; `ruff check src/ tests/` is clean
- [ ] Docs describe the exit codes, the run folder, the gate switches and the trust-boundary limitation, and CLAUDE.md lists the headless commands

#### Implementation Steps
1. `headless_support.py` with `FakeAgent` (writes fixture documents on `next`) and `FakeReviewer`.
2. E2E matrix and edge flows.
3. Interactive baseline snapshot and regression test; contract test.
4. Run the `update-docs` skill's checklist over the listed docs.

### Partition 8: Eval run and acceptance → `feat/headless-eval-run`
**Modules**: `evals/headless/reports/`, `evals/headless/reference-policy.json`
**Scope**: Run judge validation; the full Eval 1 (24 scenarios, 3 repetitions, real agent and reviewer)
and Eval 2; review of Eval 2 disagreements; fix defects found (in assets here, or in the driver on a
new `fix/headless-{topic}` branch from the initiative branch); write the acceptance record for the reference policy;
record results and thresholds in the report; document how consumers run the evals for their own policy.
**Dependencies**: Requires Partition 7

#### Artifact Type
cli

#### How to Run
- start: `python evals/headless/run_evals.py --real`
- teardown: not applicable (exits)

#### Acceptance Criteria
- [ ] The judge agrees with the hand-labeled sample at or above the threshold set in the harness before any F1 is reported as a gate
- [ ] A report exists under `evals/headless/reports/` with per-scenario scores, pooled F1 and worst repetition (Eval 1) and accuracy, wrong auto-approval rate, per-trigger recall (Eval 2)
- [ ] Gated metrics meet the policy's `acceptance_thresholds`: Eval 1 pooled F1 above 0.8; Eval 2 zero wrong auto-approvals on planted defects, at most 5% overall, zero directive auto-approvals; zero outcome mismatches; zero questions to a human
- [ ] Every Eval 2 disagreement between `decide` and the rubric judge has a recorded resolution (policy fix, rubric fix or accepted)
- [ ] The reference policy's `acceptance` block is present and `decide` in `enforce` mode accepts it; changing any rubric file makes `decide` escalate with `acceptance_missing_or_stale`
- [ ] Documentation states what to re-run when the policy, skill or engine changes

#### Implementation Steps
1. Run and review judge validation; tune judges until the agreement threshold is met.
2. Run Eval 2, triage disagreements; run Eval 1 once at small scale, then fully.
3. Fix findings; re-run; write the acceptance record and the report.
4. Document the consumer procedure.

## Sequencing

Strictly linear. Each partition merges into `initiative/headless-cicadas` before the next begins.

```
1 config → 2 driver → 3 policy → 4 approval → 5 skill → 6 eval assets → 7 verification → 8 eval run
```

This document deliberately contains no `yaml partitions` block. Per Cicadas's documented behavior,
omitting it makes `branch.py` fall back to sequential-only behavior: each `feat/` branch is a plain
branch forked from the initiative branch, with no linked worktree. Module scopes for each partition are
listed in the partition sections above; `headless.py` is extended by partitions 1 to 4 in turn and the
rubric files by partitions 2 and 5 in turn.

**Cross-partition contract:** The schemas, reason codes, exit codes and fact formats in `tech-design.md`
are frozen once the spec set is approved. The eval assets are built against the real CLI after the driver
and skill partitions, and partition 7's contract test fails if any fixture violates the CLI's validators.

## Migrations & Compat

- No data migration. All new files carry `schema_version`; absent files mean "not headless".
- Interactive Cicadas is unchanged at every merge point: markers are text-only, `kickoff` differs only
  when approval is required, `emit_event` and `get_events` change only when `drafts/{name}/` exists and
  `active/{name}/` does not.
- Existing registered initiatives and archived work are unaffected. No registry fields are added.
- Reserved exit codes leave room to extend the contract.
- Rollback: set the policy to `escalate_all` (stops auto-approval), unset `gate_all_kickoffs` and the
  environment switch (stops the gate for new runs), or revert the partitions in reverse order. Nothing
  persisted depends on them.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| `headless.py` and `rubrics/` have several writers over time | One partition at a time; each later partition starts from the merged initiative branch |
| Eval assets drift from the CLI | Built after the driver against the real CLI; frozen contracts; contract test in partition 7 |
| Interactive regression through marker edits | Marker-only diff test in partition 5 and a baseline snapshot test in partition 7 |
| Pre-kickoff event location breaks existing flows | Partition 1 ships it first with regression tests; fallback applies only when `active/{name}/` is absent |
| Gavel config differs from what the design assumes | Spike in partition 6 step 1 before any scenario work; harness layout adjusts, contracts do not |
| Eval 1 is expensive or noisy | Dry-run mode with canned outputs for CI; real run only in partition 8; repetitions and budget configurable |
| Judge cannot be trusted | Hand-labeled sample built in partition 6; agreement threshold gates F1 reporting in partition 8 |
| Findings in partition 8 require driver changes | Fixed on a new `fix/headless-{topic}` branch from the initiative branch; partition 8 re-runs afterward |

## Alternatives Considered

- **A headless section in every emergence module** (the fork's first design): rejected. It drifts from
  the interactive text, cannot be tested, and cannot be enforced; markers plus one runbook can.
- **Putting headless behavior behind flags on existing commands:** rejected. It changes interactive
  command surfaces and makes regressions hard to rule out; a separate command group keeps interactive
  paths untouched.
- **Building the evals in parallel with the code** (the earlier plan, with a stub CLI): replaced by a
  linear order for simplicity. Eval assets are built after the driver and skill partitions, against the
  real CLI, so no stub or drift management is needed. The contracts are still frozen, so the Builder may
  start the eval track earlier in a separate worktree if schedule demands.
- **A declared partitions DAG with parallel worktrees:** rejected by the Builder for simplicity.
- **One large feature branch:** rejected. Eight smaller merges keep reviews tractable.
- **Shadow-mode calibration instead of evals:** rejected by the Builder in favor of the two Gavel evals.
- **A separate repo or fork for headless mode:** rejected. The goal is the same lineage and logic in this
  repo, with interactive behavior preserved.
