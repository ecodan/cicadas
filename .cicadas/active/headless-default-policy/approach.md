---
summary: "Three partitions, sequential where they share review_policy.py: (1) policy-engine builds the schema-selected loader, hard/soft split, sampling escalation, files_read, dependency classes, the packaged default, and removes all runtime acceptance and hash code; (2) policy-cli adds `policy show|init|set`, drops `acceptance-hashes`, and surfaces warnings in status/verify; (3) evals-docs adds the release-bar tooling and eval cases, re-runs both evals against the bar of zero, records results, and updates docs. The engine ships first; the CLI follows; evals and docs close the initiative."
phase: "approach"
when_to_load:
  - "When starting registered feature branches or reviewing partition scope, sequencing, and dependencies."
  - "When deciding what work can proceed in parallel and what must wait."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts/review_policy.py"
  - "src/cicadas/scripts/headless_policy.py"
  - "evals/headless"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Alternatives Considered"
---

# Approach: headless-default-policy

## Strategy

Phased. The engine partition lands first because every other piece reads its data models (`Reason.kind`, `Decision.warnings`, schema 2 policy) and because it removes the runtime acceptance code the CLI would otherwise have to report on. The CLI follows. The evals and documentation partition goes last because the release-bar evidence must come from final engine behavior; any behavior-bearing change after the final eval run requires a re-run before release (a maintainer process rule, not a runtime check). Approver direction (round 1) shrank the plan: the skill-hash partition is gone because there is no runtime hash to narrow.

## Partitions (Feature Branches)

### Partition 1: Policy engine → `feat/policy-engine`
**Modules**: `src/cicadas/scripts/review_policy.py`, `src/cicadas/scripts/run_state.py`, `src/cicadas/headless/default-policy.json`, `src/cicadas/templates/decisions.md`, `src/cicadas/emergence/spec-review.md`
**Scope**: Schema-selected `load_policy` (packaged default for schema 2 and no file; legacy defaults for schema 1); per-build-type soft signal thresholds; hard/soft split in `decide` using the reason-code table in tech-design ADR-2; `sampled` escalates; `files_read` in `load_verdict` and the `unread_document` trigger; build-time/runtime dependency classes; warnings persisted to the run record; removal of `acceptance_valid`, `policy_hash`, `skill_hash`, `engine_hash`, the `acceptance` block and `acceptance_thresholds` (ignored when present in a file).
**Dependencies**: None

#### Artifact Type
library

#### How to Run
- start: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest tests.test_review_policy`
- teardown: not applicable

#### Acceptance Criteria
- [ ] A clean run with no project policy file yields `auto_approve` with no acceptance block anywhere (unit test on a real temp drafts folder).
- [ ] Every reason code in the ADR-2 table (`protected_path`, `migration`, `new_dependency`, `suspected_directive`, `module_overlap`, `reviewer_block`, `unresolved_findings`, `stale_verdict`, `missing_verdict`, `unread_document`), alone, yields `escalate` naming that code.
- [ ] 8 assumptions and a build-time dependency yield `auto_approve` with warnings listed.
- [ ] The same assumption count between the tweak and initiative extremes escalates for a tweak and auto-approves for an initiative; each soft signal has a warn-only test and an extreme-breach test.
- [ ] An unclassified dependency escalates; a `build-time:` dependency does not.
- [ ] A verdict without `files_read` escalates under schema 2 and is accepted under schema 1.
- [ ] Sampling rate 1.0 escalates an otherwise clean run with `sampled`; rate 0.0 never does.
- [ ] A schema 1 project file with no `mode` merges over the legacy defaults and escalates every run (`escalate_all`); one with `mode: enforce` is evaluated by the legacy path.
- [ ] A policy file with a stale `acceptance` block and `acceptance_thresholds` loads and behaves exactly like one without; the existing escalate_all tests pass unmodified; no module under `src/` references `acceptance_valid`, `skill_hash` or `engine_hash`.

#### Implementation Steps
1. Add `kind` to `Reason`, `warnings` to `Decision`, and new `Facts` fields; drop the `acceptance` parameter from `decide`.
2. Parse `files_read` and dependency classes; update the decisions template and spec-review instructions.
3. Write the schema-selected loader and the provisional `default-policy.json`; delete the acceptance and hash functions.
4. Rework `decide` into hard reasons plus soft signals with warn and extreme levels; make `sampled` a hard escalation.
5. Persist `warnings` and `reasons` in `run_state`.
6. Add unit tests for every code, signal and legacy-equivalence case; remove `test_reference_policy_acceptance_valid_if_present`.

### Partition 2: Policy CLI → `feat/policy-cli`
**Modules**: `src/cicadas/scripts/headless_policy.py`, `src/cicadas/scripts/headless.py`, `src/cicadas/scripts/headless_driver.py`
**Scope**: `headless policy show|init|set` with `--json` and no acceptance output; `show --build-type`; the empty-`protected_paths` notice; atomic writes; removal of the `acceptance-hashes` subcommand; `status`/`verify` output of warnings and escalation reasons.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py headless policy show --json`
- teardown: not applicable

#### Acceptance Criteria
- [ ] `policy show --json` in a project with no policy file exits 0 and reports source `default`, mode `enforce`, `protected_paths` and no acceptance fields; its text output carries the no-protected-paths notice.
- [ ] `policy show --build-type tweak --json` returns only the tweak thresholds; an unknown build type exits 1.
- [ ] `policy init --profile default` writes the file; a second call without `--force` exits 1 and leaves the file unchanged.
- [ ] `policy set assumptions.initiative 12` updates the file and reports old and new values with no acceptance information.
- [ ] `policy set` with an unknown key or an out-of-range value exits 1 and leaves the file byte-identical.
- [ ] `headless acceptance-hashes` fails as an unknown subcommand.
- [ ] `status --json` and `verify --json` include `warnings` and `reasons` for a run that was auto-approved with warnings.

#### Implementation Steps
1. Implement `show`, `init` and `set` with key validation.
2. Dispatch the `policy` subcommand from `headless.py`; remove `acceptance-hashes`.
3. Surface warnings and reasons in `status` and `verify`.
4. Add `tests/test_headless_policy.py` using real temp projects.

### Partition 3: Evals and docs → `feat/evals-docs`
**Modules**: `evals/headless`, `tests/test_release_bar.py`, `release-notes.md`, `src/cicadas/headless/HEADLESS.md`, `src/cicadas/README.md`, `README.md`, `agents.md`, `CLAUDE.md`
**Scope**: `evals/headless/release_bar.py` and its test; scenarios for each hard trigger and warn-only signal; a schema 2 reference policy with schema 1 kept for regression; final thresholds in `default-policy.json`; re-run Eval 1 and Eval 2 and record reports; `release-notes.md` summary; documentation.
**Dependencies**: Requires Partition 2

#### Artifact Type
cli

#### How to Run
- start: `cd evals/headless && python3 tools/run_evals.py` (exact entry point confirmed from `evals/headless/README.md` when the partition starts)
- teardown: not applicable

#### Acceptance Criteria
- [ ] Reports for this initiative show wrong auto-approval rate 0, planted auto-approvals 0, directive auto-approvals 0, outcome mismatches 0 and Eval 1 F1 at least 0.8, checked by `release_bar.py`; its unit test passes on synthetic passing and failing reports.
- [ ] Every hard trigger and each warn-only soft signal has at least one scenario.
- [ ] `release-notes.md` summarizes the results and points to the reports in `evals/headless/`.
- [ ] No documentation file states that the default is `escalate_all` or that auto-approval needs an eval-earned acceptance record; HEADLESS.md states that eval results describe the shipped defaults, that editing your policy is your choice, and that the default ships with no protected paths; `validate-skill` passes.
- [ ] The full unit suite and `ruff check src/ tests/` pass.

#### Implementation Steps
1. Add `release_bar.py`, its test, scenarios and the schema 2 reference policy.
2. Choose final thresholds from existing eval data; run Eval 1 and Eval 2 on final code and check the bar.
3. Record reports and the `release-notes.md` summary.
4. Update HEADLESS.md, README, agents.md and CLAUDE.md.

## Sequencing

Partition 1 first, then 2, then 3. Partitions 1 and 2 touch different primary files but 2 reads 1's data models and removed functions, so they stay sequential. Partition 3 waits because the evals must run on final behavior.

```mermaid
graph LR
    P1[Policy engine] --> P2[Policy CLI]
    P2 --> P3[Evals and docs]
```

### Partitions DAG

```yaml partitions
- name: feat/policy-engine
  modules: [src/cicadas/scripts/review_policy.py, src/cicadas/scripts/run_state.py, src/cicadas/headless/default-policy.json, src/cicadas/templates/decisions.md, src/cicadas/emergence/spec-review.md]
  depends_on: []

- name: feat/policy-cli
  modules: [src/cicadas/scripts/headless_policy.py, src/cicadas/scripts/headless.py, src/cicadas/scripts/headless_driver.py]
  depends_on: [feat/policy-engine]

- name: feat/evals-docs
  modules: [evals/headless, release-notes.md, src/cicadas/headless/HEADLESS.md, README.md, agents.md, CLAUDE.md, src/cicadas/README.md]
  depends_on: [feat/policy-cli]
```

## Migrations & Compat

No data migration. Schema 1 policy files keep working through the legacy path over the legacy defaults, so their own `mode` governs; schema 2 is selected by file and is the packaged default. `acceptance` blocks and `acceptance_thresholds` left in existing files are ignored without error or warning. Existing run directories verify unchanged because absent `warnings` is read as empty. The spec-set hash is untouched, so existing verdicts and approvals stay valid. The existing eval fixture keeps its schema 1 reference policy for regression comparison, and a schema 2 reference policy is added.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Threshold numbers are guesses | Start from eval data, re-run evals, adjust, and record final values in the reports; the bar is zero wrong auto-approvals |
| A late change invalidates the eval evidence | Run the final evals last; `release_bar.py` is run before every release |
| Removing acceptance code breaks an old caller or doc | Grep `src/`, tests and docs for `acceptance`, `skill_hash`, `engine_hash` and `acceptance-hashes` in Partition 1 and 2 acceptance checks |
| Eval cost (about 30 minutes and 15 dollars per full run) | Run targeted scenarios while iterating and one full run to freeze |
| Human approval is required for this initiative's own specs | The run escalates by design; no step in this plan self-approves |

## Alternatives Considered

- **Keep a narrowed skill hash and runtime acceptance:** rejected by the approver; quality is a maintainer release gate, and a runtime check made users pay for it.
- **One large partition:** rejected; it makes review harder.
- **Replace the policy engine with a rules DSL:** rejected as out of scope; the existing pure function plus data file is sufficient.
- **Auto-approve a sampled run with an audit flag:** rejected; a flag nobody reads is not an audit, so a sampled run escalates.
