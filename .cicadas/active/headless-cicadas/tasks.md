---
summary: "Ordered, testable tasks for the eight partitions of headless-cicadas, in strict linear build order: config, driver, policy, approval, skill, eval assets, verification, eval run. There is no parallel track and no declared DAG. Each partition ends with Reflect, code review, index update and merge into the initiative branch (feature PRs are off); late fixes found by the eval run go on a new fix/ branch. The initiative boundary updates canon, archives and opens the single PR."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
  - "When checking partition progress, PR boundaries, or execution sequencing."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts/, src/cicadas/emergence/, src/cicadas/headless/, src/cicadas/rubrics/, src/cicadas/templates/"
  - "tests/test_headless_*.py, tests/headless_support.py, evals/headless/"
index:
  config: "## Partition: feat/headless-config"
  driver: "## Partition: feat/headless-driver"
  policy: "## Partition: feat/headless-policy"
  approval: "## Partition: feat/headless-approval"
  skill: "## Partition: feat/headless-skill"
  eval_assets: "## Partition: feat/headless-eval-assets"
  verification: "## Partition: feat/headless-verification"
  eval_run: "## Partition: feat/headless-eval-run"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/headless-config"
---

# Tasks: headless-cicadas

<!-- Mode: Feature Mode. One section per partition from approach.md, in strict build order; ids are unique across the file. -->
<!-- Lifecycle: initiative PR only (features: false), so no per-feature Open PR tasks. -->
<!-- Requirement references (FR-n) point to technical-brief.md. -->

## Partition: feat/headless-config

- [ ] Write `headless_config.py`: preset key table with allowed values for `headless`, `build_type`, `pace`, `initiative_profile`, `requirements`, `references`, `intent`, `commit`, `max_check_attempts`; typed loader for `emergence-config.json` (FR-1) <!-- id: 1 -->
- [ ] Add validation on the merged config (existing values plus new ones): `headless=true` with `build_type` initiative or auto requires `pace=all`; a key still missing is not an error here (FR-1) <!-- id: 2 -->
- [ ] Refuse policy-owned keys (`approved_status`, thresholds, mode, `gate_all_kickoffs`, `approvers`) in `configure`, naming the policy file (FR-1) <!-- id: 3 -->
- [ ] Add `headless.py` with the argparse dispatcher, `--json` plumbing, the `HeadlessError` type with `code` and `fix`, and `configure`; other subcommands exit 1 with `not_implemented` (FR-3) <!-- id: 4 -->
- [ ] Register `headless` in `command_registry.py` and confirm `cicadas.py headless --help` lists it <!-- id: 5 -->
- [ ] Make `create_lifecycle.py` refuse to rebuild an existing `lifecycle.json` when `headless` is true (add `--force`); unchanged otherwise (FR-1) <!-- id: 6 -->
- [ ] Add the draft-folder fallback to `emit_event.py` (write to `drafts/{name}/` only when `active/{name}/` is absent and the draft folder exists) (FR-10) <!-- id: 7 -->
- [ ] Add the same lookup to `get_events.py` (FR-10) <!-- id: 8 -->
- [ ] Add `resolve_approvers()` (policy list, else global config list, `CICADAS_GLOBAL_CONFIG` override) and a policy/env loader skeleton `load_policy_settings()` (FR-7) <!-- id: 9 -->
- [ ] Write `tests/test_headless_config.py`: bad enum, merged-config validation, policy-key refusal, lifecycle protection, approver resolution <!-- id: 10 -->
- [ ] Write `tests/test_headless_events.py`: pre-kickoff events land in drafts, kickoff carries the log into active, existing flows unchanged <!-- id: 11 -->
- [ ] Run the full existing test suite and `ruff check src/ tests/`; confirm no regressions <!-- id: 12 -->
- [ ] Reflect: update active specs to match code; run Code Review; `update-index`; merge `feat/headless-config` into `initiative/headless-cicadas`; run `cleanup-worktree` <!-- id: 13 -->

## Partition: feat/headless-driver

- [ ] Write `run_state.py`: `RunState` dataclass mirroring `run.json`, schema validation, `schema_version` handling (refuse newer major), atomic save (temp file and rename) (FR-3) <!-- id: 20 -->
- [ ] Add the phase transition table from ADR-1 as a pure `transition()`; every illegal move raises; add terminal-phase and live-run helpers (FR-3) <!-- id: 21 -->
- [ ] Add `locked()` using `fcntl.flock` non-blocking on `run.lock`, and `record_failure_best_effort()` that never raises (FR-3) <!-- id: 22 -->
- [ ] Write `spec_hash.py`: document list per build type and profile, normalization (CRLF to LF, single trailing newline), ordered sha256 over documents, `decisions.md`, `consistency-findings.md`, `lifecycle.json` (FR-7) <!-- id: 23 -->
- [ ] Write `rubric.py`: loader that extracts and validates the fenced JSON block; criterion dataclass; runner (FR-4b) <!-- id: 24 -->
- [ ] Implement the ten deterministic checks: `front_matter_keys`, `progress_complete`, `sections_nonempty`, `no_placeholders`, `table_has_rows`, `every_fr_has_acceptance`, `partitions_have_modules`, `tasks_map_to_partitions`, `tasks_cover_requirements`, `links_resolve` (FR-4b) <!-- id: 25 -->
- [ ] Write the 12 rubric files (`prd`, `ux`, `technical-brief`, `operator-experience`, `tech-design`, `approach`, `tasks`, `tweaklet`, `buglet`, `decisions`, `consistency-findings`, `requirements-intake`) with prose and deterministic criteria, and an empty judged-criteria section for partition 5; `requirements-intake` carries the intake criteria (states a goal, has an acceptance signal, identifies the affected area, no contradiction) each with a `question` (FR-4b, FR-2) <!-- id: 26 -->
- [ ] Implement plan construction per build type and profile, starting with `intake`, including the `scope` step for `auto` and the `consistency` and `drafting_complete` steps for initiatives (FR-2, FR-4) <!-- id: 27 -->
- [ ] Implement `start`: presets check with named-key errors, source read and `source_hash`, `run.json` creation right after the presets check, lock, `intent` derivation, `--restart` for failed runs (FR-1, FR-2, FR-3) <!-- id: 28 -->
- [ ] Implement `next` (drafter role): returns step, document, template, instructions, inputs as paths and index keys, output path, rubric path, checks (FR-3) <!-- id: 29 -->
- [ ] Implement `check`: runs deterministic criteria for the current document, exit 3 with criterion ids on failure, advance on success, retry counting and `check_retries_exhausted` escalation, and freeze detection: while `needs_review`, `check`, `next` and `decide` recompute the hash and exit 1 with `spec_frozen_modified` if it differs from `frozen_hash` (FR-4, FR-7) <!-- id: 30 -->
- [ ] Implement the `intake` step: `next` returns the source and `requirements-intake` rubric; `check` validates `intake.json` (schema, every criterion once, `source_hash` matches), moves to `blocked` and writes `questions.md` (exit 20) when a blocking criterion failed, exit 3 when missing or malformed (FR-2) <!-- id: 40 -->
- [ ] Implement `scope`: record type and reason, restart the plan for `auto`, escalate with `scope_needs_initiative` for a preset type (FR-2) <!-- id: 31 -->
- [ ] Implement `verify`: derive outcome and exit code from `run.json` plus file checks, including re-running `check` rules on an approved run; exit 1 `run_incomplete` for `configured`, `drafting`, `drafted`, `revising`, approved-not-kicked-off and `abandoned` runs (FR-8) <!-- id: 32 -->
- [ ] Implement source-change detection: `check` and `decide` recompute the requirements source hash and fail with `source_changed` (exit 3 in `check`, escalate in `decide`) when it differs from `run.json.source.sha256`; unit tests for both (FR-2, FR-6) <!-- id: 41 -->
- [ ] Implement the step commit: `git add` only the run folder, commit `headless({name}): {step}`, `commit=false` skip, `git_dirty` refusal, non-git no-op (FR-3) <!-- id: 33 -->
- [ ] Emit `headless.started`, `.step`, `.checked`, `.failed` events through `emit` (FR-10) <!-- id: 34 -->
- [ ] Write `tests/test_headless_run_state.py` and `tests/test_headless_spec_hash.py`: transitions, atomicity, lock, corrupt-state exit 1, hash stability and sensitivity <!-- id: 35 -->
- [ ] Write `tests/test_headless_rubric.py`: every deterministic check passes on a good fixture and fails on a seeded defect <!-- id: 36 -->
- [ ] Write `tests/test_headless_driver.py`: `start`, `next`, `check`, `scope`, `verify` over all five build types and exit codes 0, 1, 3, 10, 20, including the intake step, `spec_frozen_modified`, `source_changed` and `run_incomplete` <!-- id: 37 -->
- [ ] Verify 90%+ line coverage on `run_state.py`, `spec_hash.py`, `rubric.py`; run the full suite and ruff <!-- id: 38 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-driver` into the initiative branch; run `cleanup-worktree` <!-- id: 39 -->

## Partition: feat/headless-policy

- [ ] Extract `modules_overlap(a, b)` from `check.py` as a pure function; keep `check_conflicts` behavior and output identical; add tests (FR-6) <!-- id: 50 -->
- [ ] Write templates `decisions.md` (entry format with `kind: assumption|scope|directive|dependency|migration`), `consistency-findings.md` (with `## Unresolved`), and `review-policy.json` (FR-6, FR-4) <!-- id: 51 -->
- [ ] Write `review_policy.py` loaders and validators for the policy and for `spec-review.json` (required keys, enums, confidence range, `schema_version`) (FR-5, FR-6) <!-- id: 52 -->
- [ ] Implement `collect_facts`: partitions and modules, task count, new dependencies, migrations, assumptions, directives, unresolved findings, protected-path matches, module overlap with other registered initiatives, and reviewer-category flags; when `approach.md` has no `yaml partitions` block, use the heading fallback parser (`### Partition N: title → `feat/...`` plus the next `**Modules**:` line), and make the `partitions_have_modules` and `tasks_map_to_partitions` rubric checks use the same parser (FR-6, FR-4b) <!-- id: 53 -->
- [ ] Implement `decide` as a pure function: all reason codes in fixed order, `blocked` precedence, `escalate` triggers, tie and missing-input handling, previously-escalated rule; missing or stale verdict escalates with `missing_verdict` or `stale_verdict`, while a malformed `spec-review.json` exits 1 with `malformed_verdict` (FR-6) <!-- id: 54 -->
- [ ] Implement deterministic sampling from the spec-set hash and policy salt (FR-6) <!-- id: 55 -->
- [ ] Implement the acceptance check: recompute policy, skill and engine hashes, compare with the record, re-evaluate metrics against `acceptance_thresholds` (FR-6, FR-11) <!-- id: 56 -->
- [ ] Add `headless acceptance-hashes` with the three hash definitions from ADR-8 (FR-11) <!-- id: 57 -->
- [ ] Add `headless next --role reviewer`: prints the current hash and the ordered file list to review (FR-5) <!-- id: 58 -->
- [ ] Add `headless decide` including `--evaluate-only`, writing the decision into `run.json` (storing `frozen_hash` on an escalate), `headless.reviewed` and `headless.decided` events (FR-6, FR-10) <!-- id: 59 -->
- [ ] Add `headless escalate` in three modes: needs review (writes `escalation.md`, stores `frozen_hash`, exit 10), `--blocked` (writes `questions.md`, exit 20), `--abandon` (FR-7) <!-- id: 60 -->
- [ ] Write `tests/test_headless_policy.py`: one table-driven test per reason code, determinism across 100 runs, hidden-migration case via reviewer flag, tweak and bug fixtures not escalated for missing initiative-only files <!-- id: 61 -->
- [ ] Write `tests/test_headless_acceptance.py`: record missing, each hash stale, thresholds failing, passing record accepted <!-- id: 62 -->
- [ ] Write a template regression test that the fact parsers still match the template headings <!-- id: 63 -->
- [ ] Run the full suite and ruff <!-- id: 64 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-policy` into the initiative branch; run `cleanup-worktree` <!-- id: 65 -->

## Partition: feat/headless-approval

- [ ] Implement `run_state.approval_required(name)` and `approval_valid(name)` (run.json present, `headless: true`, `CICADAS_REQUIRE_APPROVAL=1`, or policy `gate_all_kickoffs`) and the approval validity check, both in `run_state.py` (FR-7) <!-- id: 70 -->
- [ ] Add the guard at the top of `kickoff()`; refusals print `[ERR] approval_required|hash_mismatch|state_unreadable` with `fix:` and `sys.exit(1)` before any move, registration or branch; non-gated kickoffs are unchanged (FR-7) <!-- id: 71 -->
- [ ] Implement `approve` with optional `--by`, allowlist enforcement, recording hash, identity and time, `headless.approved` event (FR-7) <!-- id: 72 -->
- [ ] Wire the auto path: on `auto_approve`, `decide` records `approval.path = auto` and calls `kickoff()` with the stored intent, then moves the phase to `kicked_off` (FR-7) <!-- id: 73 -->
- [ ] Implement `resume` mode selection from `run.json`; feedback mode copies and records `feedback/round-N/` without overwriting earlier rounds, clears `frozen_hash` and moves to `revising`; blocked mode copies `answers.md` to `feedback/round-N/`, then re-issues the blocked step (`run.json.blocked_step`) with the answers added to `inputs`; finished-approved mode runs kickoff (FR-7) <!-- id: 74 -->
- [ ] Implement `revising` completion: `check` returning to `drafted` and the `previously_escalated` rule on the next `decide` (FR-7) <!-- id: 75 -->
- [ ] Add the `Headless: {phase} ({outcome})` line to `status.py` for headless runs only (FR-10) <!-- id: 76 -->
- [ ] Verify `archive.py` keeps `run.json`, `decisions.md`, `spec-review.json`, `consistency-findings.md`, `feedback/`; change it only if artifacts are dropped (FR-10) <!-- id: 77 -->
- [ ] Write `tests/test_headless_gate.py`: no approval, wrong hash, unreadable state, `run.json` deleted with each of the three switches set, auto path, human path, edit-after-approve, non-headless unchanged <!-- id: 78 -->
- [ ] Write `tests/test_headless_resume.py`: feedback rounds, blocked with and without answers, approve allowlist cases <!-- id: 79 -->
- [ ] Confirm the event sequences from `get-events` for the auto, escalate-then-approve, and blocked paths <!-- id: 80 -->
- [ ] Run the full existing kickoff, status and archive tests unchanged, plus ruff <!-- id: 81 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-approval` into the initiative branch; run `cleanup-worktree` <!-- id: 82 -->

## Partition: feat/headless-skill

- [ ] Inventory every interaction point across `emergence/*.md` and `SKILL.md` and agree the final marker ids (start-flow questions and lifecycle rebuild, Scope Gate, untrusted-input, tasks always-present, Consistency Check, approach artifact-type, multi-repo escalation, tweak intake, bug reproduction, escalate-to-initiative, no-proceed-without-approval) (FR-9) <!-- id: 90 -->
- [ ] Insert `[Builder gate: id]` markers at each point with no other text change (FR-9) <!-- id: 91 -->
- [ ] Write `headless/HEADLESS.md`: the "never ask" rule first, the driver loop, the marker table with one resolution per id, directive handling, the orchestrator-runs-approve recommendation, and the trust-boundary and accepted-limitation statements (FR-9) <!-- id: 92 -->
- [ ] Write `emergence/spec-review.md` with Role, Process, Algorithm and Report sections, fresh-context instructions, rubric application, finding `category` and `criterion` rules, and `spec-review.json` output (FR-5) <!-- id: 93 -->
- [ ] Write judged criteria and prompts for each of the 12 rubrics, including cross-document criteria (FR-4b) <!-- id: 94 -->
- [ ] Extend `validate_skill.py`: marker scan against the `HEADLESS.md` table in both directions; rubric presence and JSON validity (FR-9, FR-4b) <!-- id: 95 -->
- [ ] Update `SKILL.md` references: the `headless` command group, `HEADLESS.md` pointer, and the rule that interactive behavior is unchanged (FR-9) <!-- id: 96 -->
- [ ] Write `tests/test_headless_skill.py`: unmapped marker, stale map row, missing or malformed rubric, shipped skill passes <!-- id: 97 -->
- [ ] Add a diff check that each emergence module differs from `master` only by marker insertions <!-- id: 98 -->
- [ ] Run the full suite and ruff <!-- id: 99 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-skill` into the initiative branch; run `cleanup-worktree` <!-- id: 100 -->

## Partition: feat/headless-eval-assets

- [ ] Spike Gavel: read its config schemas, install a pinned version in `evals/headless/pyproject.toml`, run one scenario through `ScriptInputProcessor` against the real CLI, record findings in the harness README (FR-11) <!-- id: 130 -->
- [ ] Author the fictitious fixture repo (modules for billing, auth, reporting, a CLI, a library; enough structure for overlap, protected paths, dependencies and migrations) and its pinned snapshot (FR-11) <!-- id: 132 -->
- [ ] Define the scenario matrix and schema: 24 scenarios across product 3, technical 4, mixed 2, tweak 4, bug 4, auto 3, tweak-to-initiative 1, blocked 2, directive 1; labeled planted defects for protected path, hidden migration, ambiguous requirement, new dependency, directive text, module overlap (FR-11) <!-- id: 133 -->
- [ ] Write the 24 requirements sources (`scenarios/NN-name.md`) (FR-11) <!-- id: 134 -->
- [ ] Write the 24 gold label files (build type, expected requirements, expected decisions, expected outcome, expected reason codes) (FR-11) <!-- id: 135 -->
- [ ] Write a scenario validator and confirm at least 10 gold auto-approve and at least 6 gold escalate-or-blocked, at least two scenarios per supported type (FR-11) <!-- id: 136 -->
- [ ] Build the Eval 2 synthetic artifact sets with gold decisions: a pair just below and just above each policy threshold, one case per reason code, and adversarial cases (PASS over a planted defect, stale hash, missing inputs, directive text) (FR-11) <!-- id: 137 -->
- [ ] Write the Eval 2 decision-model rubric (the policy's triggers and tie rules as a document the judge applies independently) (FR-11) <!-- id: 138 -->
- [ ] Write `tools/run_scenario.py`: copy the fixture repo to a temp dir, write presets, run the agent command (`CICADAS_EVAL_AGENT_CMD`), run the reviewer command, run `decide --evaluate-only` and `verify`, print one JSON object (FR-11) <!-- id: 139 -->
- [ ] Write `tools/run_decide.py` for Eval 2 subjects (FR-11) <!-- id: 140 -->
- [ ] Write the Gavel config: `agents.json`, `eval_config.json`, scenario generators, repetitions and budget settings, and gates (FR-11) <!-- id: 141 -->
- [ ] Write the Eval 1 judges: content completeness against gold labels (precision, recall, F1 per scenario), rubric conformance reported separately, type accuracy; plus deterministic scorers (documents exist, `check` passes, no question to a human) (FR-11) <!-- id: 142 -->
- [ ] Write the Eval 2 scorers: `exact_match` against gold, rubric-applying judge for disagreement reports, wrong auto-approval and wrong escalation rates, per-trigger recall (FR-11) <!-- id: 143 -->
- [ ] Build the hand-labeled judge-validation sample: at least 30 matches across at least 6 scenarios, and the agreement computation (FR-11) <!-- id: 144 -->
- [ ] Write `run_evals.py` with `--dry-run` (canned agent and judge outputs, byte-identical stored report), `--real`, gates, and the `acceptance` block writer using `acceptance-hashes` (FR-11) <!-- id: 145 -->
- [ ] Add `evals/headless` to `scan_exclude_paths` in `.cicadas/config.json`; confirm it is absent from packaged skill output (FR-11) <!-- id: 146 -->
- [ ] Write the reference policy file and the harness README for consumers (FR-11) <!-- id: 147 -->
- [ ] Run `run_scenario.py` and `run_decide.py` end to end against the real CLI on two scenarios and two synthetic sets; fix any asset or contract mismatch (FR-11) <!-- id: 148 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-eval-assets` into the initiative branch; run `cleanup-worktree` <!-- id: 149 -->

## Partition: feat/headless-verification

- [ ] Write `tests/headless_support.py`: `FakeAgent` (writes valid fixture documents when `next` asks), `FakeReviewer` (writes configurable verdicts), helpers to build runs for each type <!-- id: 110 -->
- [ ] Write `tests/test_headless_e2e.py` covering exits 0, 10, 20, 1 for product, technical and mixed initiatives, tweak and bug (FR-8) <!-- id: 111 -->
- [ ] Add e2e flows: escalate, feedback, resume, re-review, approve, kickoff; blocked, answers, resume; `auto` sizing including tweak-to-initiative switch (FR-2, FR-7) <!-- id: 112 -->
- [ ] Write `tests/test_headless_interactive.py`: baseline snapshot of the emergence modules' non-marker text and prompts, and a regression assertion (FR-9) <!-- id: 113 -->
- [ ] Write `tests/test_headless_contract.py`: validate `evals/headless/` fixtures with `review_policy` and `run_state` validators and the `decisions.md` entry parser <!-- id: 114 -->
- [ ] Add the opt-in agent-in-the-loop test that fails if any question is addressed to a human during a run <!-- id: 115 -->
- [ ] Update `README.md`, `src/cicadas/README.md`, `HOW-TO.md` for the headless commands, exit codes, run folder, gate switches and limitations <!-- id: 116 -->
- [ ] Update `CLAUDE.md` command list, architecture notes and test conventions for the headless modules <!-- id: 117 -->
- [ ] Run `uv run pytest` in full and `ruff check src/ tests/`; confirm the matrix is green <!-- id: 118 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-verification` into the initiative branch; run `cleanup-worktree` <!-- id: 119 -->

## Partition: feat/headless-eval-run

- [ ] Run the judge-validation sample; tune judges until agreement meets the harness threshold (FR-11) <!-- id: 160 -->
- [ ] Run Eval 2 in full; triage every disagreement between `decide` and the rubric judge as a policy fix, rubric fix or accepted, and record each resolution (FR-11) <!-- id: 161 -->
- [ ] Run Eval 1 at small scale (a few scenarios, one repetition) to size cost and catch harness defects (FR-11) <!-- id: 162 -->
- [ ] Run Eval 1 in full (24 scenarios, 3 repetitions, real agent and reviewer) (FR-11) <!-- id: 163 -->
- [ ] Fix findings: asset defects in this partition; driver or skill defects on a new `fix/headless-{topic}` branch from the initiative branch, merged before re-running the affected evals (FR-11) <!-- id: 164 -->
- [ ] Write the report under `evals/headless/reports/` with per-scenario scores, pooled F1, worst repetition, accuracy, wrong auto-approval rate, per-trigger recall (FR-11) <!-- id: 165 -->
- [ ] Write the `acceptance` block into `reference-policy.json`; confirm `decide` in `enforce` accepts it and escalates with `acceptance_missing_or_stale` after touching a rubric (FR-11) <!-- id: 166 -->
- [ ] Document what to re-run when the policy, skill or engine changes, and how a consumer runs the harness against their own policy (FR-11) <!-- id: 167 -->
- [ ] Reflect: update active specs; run Code Review; `update-index`; merge `feat/headless-eval-run` into the initiative branch; run `cleanup-worktree` <!-- id: 168 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, archive --type initiative, update-index, commit) before opening the PR <!-- id: complete-initiative -->
- [ ] Open PR: initiative/headless-cicadas → master and await merge approval before continuing <!-- id: PR-initiative -->
