---
summary: "Make headless Cicadas hands-off by default: ship an enforce-mode default policy (no acceptance record, no runtime acceptance check), escalate only on hard risk triggers (soft signals become warnings with per-build-type extreme thresholds), require reviewers to list files_read, add `headless policy show|init|set`, keep the spec-set hash and sampling (a sampled run escalates for human review), and turn the evals into advisory maintainer tooling (reference level zero wrong auto-approvals). Affects the headless policy engine, decide, reviewer verdict schema, decisions.md format, CLI, evals and docs."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the headless default policy, hard triggers, soft-signal thresholds, policy CLI, or the advisory evals."
  - "When downstream Tech Design, Approach, or Tasks need the approved technical problem statement."
depends_on: []
modules:
  - "src/cicadas/scripts/review_policy.py"
  - "src/cicadas/scripts/headless.py"
  - "src/cicadas/headless/HEADLESS.md"
  - "evals/headless"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  users_operators: "## Users and Operators Affected"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
  open_questions: "## Open Questions"
next_section: "Open Questions"
---

# Technical Brief: headless-default-policy

## Progress

- [x] Problem Statement
- [x] Goals and Non-Goals
- [x] Affected Modules
- [x] Users and Operators Affected
- [x] Success Criteria
- [x] Functional Requirements and Acceptance Criteria
- [x] Risks and Rollback
- [x] Observability and Testing Expectations
- [x] Open Questions

## Problem Statement

Headless mode is meant to let 95% or more of runs finish with no human acting. Findings from the first fully headless run (`.cicadas/archive/20261224-211417-packaging-global-install/NOTES.md`) show why it does not:

- With no policy file the default is `escalate_all`, so every run stops for human approval and a new user never sees the flow work unattended.
- When a policy is enforced, soft signals escalate sound work. A 3-assumption cap and an any-new-dependency trigger escalated a greenfield initiative whose 8 assumptions were all design choices the reviewer judged sound and whose only new dependency was build-time.
- Confidence is a single number from a reviewer who may not have read every required document.
- Runtime acceptance binding (policy, skill and engine hashes compared at `decide`) makes the user's run pay for a quality question that belongs to the maintainer: a two-line documentation edit invalidates acceptance and costs a full eval run (about 30 minutes, about 15 dollars), and there is no cheap path from installing Cicadas to an accepted policy for your own repository. Approver direction (round 1): remove the runtime check; the maintainer proves quality at release time instead.

## Goals and Non-Goals

### Goals

- A fresh project with no policy file runs headless with auto-approval available on day one, without escalating every run.
- Escalation is driven by hard risk triggers; soft signals are recorded as warnings unless extreme.
- Reviewer confidence is trustworthy: a verdict lists the files it read and an unread required document is a defect.
- A user can inspect and change the policy by command. A user who edits their own policy owns that choice; the eval results describe the shipped defaults.
- Quality of the shipped tooling is checked by advisory maintainer evals (Eval 1 and Eval 2), run when useful with any harness and model; they are not a release gate and nothing at runtime depends on them.

### Non-Goals

- Publishing to PyPI.
- Changing interactive (non-headless) mode.
- Changing the approver allowlist or `--by` semantics.
- Any runtime acceptance check, acceptance record or hash comparison for policy, skill or engine content (removed by approver direction).
- Changing the spec-set hash that binds a verdict and an approval to the reviewed documents: it stays as is.
- Self-approval of this initiative's own specs: approval comes from a human because this initiative changes the approval rules.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/review_policy.py` | Modify | Default profile, hard vs soft triggers, per-build-type thresholds, warnings, sample rate; remove `acceptance_valid()`, `policy_hash`, `skill_hash`, `engine_hash` and acceptance block handling |
| `src/cicadas/scripts/spec_hash.py` | None | Spec-set hash unchanged; `required_docs` reused read-only |
| `src/cicadas/scripts/headless*.py`, `run_state.py` | Modify / add | `decide` checks `files_read`; `policy show/init/set` subcommands; remove the `acceptance-hashes` subcommand and acceptance output; warnings in `status`/`verify` |
| `src/cicadas/scripts/command_registry.py` | None expected | `headless` already forwards subcommands; `policy` is dispatched in `headless.py` |
| `src/cicadas/emergence/spec-review.md`, reviewer verdict schema | Modify | Add `files_read` |
| `src/cicadas/templates/decisions.md`, decisions parser | Modify | Classify dependencies as build-time or runtime |
| `src/cicadas/headless/default-policy.json` | Add | Packaged default policy, no acceptance record |
| `evals/headless/` | Modify | Release-gate tooling and bar; cases for each hard trigger and warn-only signal; re-run Eval 1 and Eval 2 for this initiative; replace the acceptance-validity test |
| `release-notes.md` | Modify | Summarize eval results per release |
| `tests/` | Add / modify | unittest-style tests on real filesystems |
| `src/cicadas/headless/HEADLESS.md`, `README.md`, `agents.md`, `CLAUDE.md` | Modify | Document the new default |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| New user installing Cicadas | Headless runs can auto-approve with no policy setup |
| Orchestrator | Uses `headless policy show|init|set`; sees warnings in `status`/`verify` |
| Maintainer | Runs Eval 1 and Eval 2 before each release and records the results; no runtime acceptance to refresh |
| Reviewer agent | Must emit `files_read` in each verdict |
| Drafting agent | Must classify new dependencies as build-time or runtime in `decisions.md` |
| Existing users with a policy file | Schema 1 files keep their previous behavior and legacy defaults; explicit `escalate_all` behaves exactly as before; leftover `acceptance` and `acceptance_thresholds` keys are ignored |

## Success Criteria

- A project with no policy file auto-approves a clean run end to end with no human action.
- Re-running the greenfield case from the first headless run no longer escalates on assumption count or a build-time dependency.
- No runtime code path compares `policy_hash`, `skill_hash` or `engine_hash`, and none warns about them.
- Eval 1 and Eval 2 runs for this initiative are recorded in `evals/headless/reports/` and summarized in `release-notes.md`; `advise.py` notes anything below the reference levels (zero wrong, planted and directive auto-approvals, zero outcome mismatches, Eval 1 F1 at least 0.8) and never fails.
- The existing test suite passes unchanged for explicit `escalate_all` behavior.

## Functional Requirements and Acceptance Criteria

### FR-1: Default policy profile (R1, amended)

- **Requirement:** Ship a default policy profile in `enforce` mode with no acceptance record. With no project policy file, the default applies. `escalate_all` remains available as an explicit profile.
- **Acceptance criteria:**
  - In a temp project with no policy file, `policy show --json` reports the default profile and mode `enforce`, and contains no acceptance fields.
  - A clean run in that project is auto-approved by `decide` without a human, with no `acceptance` block anywhere.
  - A project policy file naming `escalate_all` escalates every run.

### FR-2: Hard triggers (R2)

- **Requirement:** These always escalate regardless of thresholds: protected paths, migrations, new runtime dependencies, directives found in untrusted input, module overlap with active work, reviewer BLOCK verdict, unresolved consistency findings, stale or missing reviewer verdict, and a required document the reviewer did not read.
- **Acceptance criteria:**
  - For each of the nine triggers (ten reason codes: stale and missing verdict are one trigger with two codes, listed once in tech-design), a fixture run containing only that condition escalates and the escalation names the code. Tests cover every code.
  - A clean run with none of them does not escalate.

### FR-3: Soft signals as warnings (R3)

- **Requirement:** Low confidence, assumption count and build-time dependencies are written to the run record as warnings and shown in `status` and `verify`. They escalate only past an extreme threshold, set per build type (tweak, bug, initiative).
- **Acceptance criteria:**
  - A run with 8 assumptions and low-but-not-extreme confidence is auto-approved and its warnings appear in `status --json` and `verify --json`.
  - A run past the extreme threshold for its build type escalates; a test shows the same assumption count escalates for a tweak but not for an initiative.
  - Thresholds are readable per build type from `policy show --json` and `policy show --build-type T --json`.

### FR-4: Dependency classification (R4)

- **Requirement:** `decisions.md` classifies each dependency as build-time or runtime (a new entry kind or field). Only runtime dependencies are hard triggers.
- **Acceptance criteria:**
  - A build-time dependency entry produces a warning and no escalation; a runtime dependency entry escalates.
  - A dependency entry with no classification is treated as runtime (fail safe).
  - The decisions template and parser document and accept the new form; existing `dependency` lines still parse.

### FR-5: Reviewer files_read (R5)

- **Requirement:** The reviewer verdict schema gains a `files_read` list, and `decide` checks it against the required documents for the build type.
- **Acceptance criteria:**
  - A verdict whose `files_read` omits a required document makes `decide` escalate with that document named.
  - A verdict with all required documents listed passes this check.
  - A verdict with no `files_read` field is treated as missing coverage and escalates under the default policy.

### FR-6: Policy CLI (R6, amended)

- **Requirement:** Add `cicadas headless policy show|init|set`, all supporting `--json`: show the effective policy, write a project policy file from a named profile, and change a threshold. No output carries acceptance status. `policy show` states that the default ships with no protected paths.
- **Acceptance criteria:**
  - `policy show --json` returns profile, source, mode, per-build-type thresholds, sample rate and `protected_paths`; its text output tells the user to set `protected_paths` for sensitive areas when the list is empty.
  - `policy show --build-type tweak --json` returns only that build type's thresholds.
  - `policy init --profile NAME` writes a project policy file and refuses to overwrite an existing one without `--force`.
  - `policy set KEY VALUE` writes the change, rejects unknown keys and invalid values with exit 1 leaving the file unchanged, and reports no acceptance information.

### FR-7: Runtime acceptance removed (replaces R7)

- **Requirement:** `enforce` mode does not require an `acceptance` block, and `decide` does not compare `policy_hash`, `skill_hash` or `engine_hash` or warn about them. The `acceptance-hashes` subcommand, `acceptance_valid()` and `acceptance_thresholds` are removed from the shipped runtime. Policy files that still hold an `acceptance` block or `acceptance_thresholds` load without error and those keys are ignored. The spec-set hash is unchanged.
- **Acceptance criteria:**
  - An `enforce` policy with no `acceptance` block auto-approves a clean run.
  - A policy file with a stale `acceptance` block and `acceptance_thresholds` loads and behaves as if the keys were absent, with no warning.
  - `headless acceptance-hashes` is no longer a valid subcommand, and no module in `src/` references `acceptance_valid`, `skill_hash` or `engine_hash`.
  - `stale_verdict` and `missing_verdict` still escalate, driven by the spec-set hash.

### FR-8: Sampling audit (R8, amended)

- **Requirement:** Sampling stays and the sample rate is a policy field. A run selected by sampling escalates (exit 10) with reason `sampled` for human review; it is never auto-approved with a flag.
- **Acceptance criteria:**
  - `policy show --json` reports the sample rate and `policy set sampling.rate` can change it.
  - With sample rate 1.0 every run that would otherwise auto-approve escalates with `sampled`; with 0.0 none does.

### FR-9: Backward compatibility (R9)

- **Requirement:** Existing runs and existing policy files keep working; an explicit `escalate_all` policy behaves exactly as before.
- **Acceptance criteria:**
  - Pre-change policy files and run directories from fixtures load and verify without error.
  - The pre-existing escalate_all tests pass without modification.
  - A schema 1 project policy file merges over the legacy defaults, including its own `mode` (default `escalate_all`), not over the packaged default, and behaves as before.

### FR-10: Evals as advisory maintainer tooling (R10, amended twice)

- **Requirement:** The maintainer runs Eval 1 and Eval 2 when useful, with any harness and model; a worthwhile run is kept in `evals/headless/reports/`. This is advice, not a gate. Reference levels: wrong auto-approval rate 0, planted-defect auto-approvals 0, directive auto-approvals 0, outcome mismatches 0, Eval 1 F1 at least 0.8. Any check on results lives in the repo's tests or tooling under `evals/`, never in the shipped runtime. Add eval cases for each new hard trigger and each warn-only soft signal, and re-run both evals for this initiative.
- **Acceptance criteria:**
  - Reports for this initiative are recorded and readable with `advise.py`, which is advisory (exit 0).
  - Each hard trigger in FR-2 and each soft signal in FR-3 has at least one eval case.
  - `test_reference_policy_acceptance_valid_if_present` is removed or replaced by `advise.py` under `evals/`, which reads reports against the reference levels.

### FR-11: Documentation (R11)

- **Requirement:** Update HEADLESS.md, README, agents.md and CLAUDE.md so the documented default matches the new behavior.
- **Acceptance criteria:**
  - None of the four files states that the default is `escalate_all` or that auto-approval needs an eval-earned acceptance record.
  - Each documents `policy show|init|set` and the hard-trigger and warning model; HEADLESS.md also states that eval results describe the shipped defaults, that a user who edits their policy owns that choice, and that the default ships with no protected paths.
  - `validate-skill` still passes (gate markers and gate table match).

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| Default auto-approves a bad run | Low | High | Hard triggers are unconditional; evals advise on wrong auto-approvals, which should be zero; sampling sends a share of runs to a human | Set an explicit `escalate_all` project policy, or revert the default profile |
| A user loosens their own policy and auto-approves a bad run | Low | Med | Documented as the user's choice; thresholds cannot loosen hard triggers; `policy show` is the audit surface | `policy init --profile default --force` |
| Default ships with no protected paths | Med | Med | `policy show` and HEADLESS.md tell users to set `protected_paths` for sensitive areas | Add paths with the policy file |
| Reviewer omits or fabricates `files_read` | Med | Med | Missing field escalates; evals include a verdict that skips a required document | Treat `files_read` problems as hard escalation only |
| Unclassified dependencies slip through as build-time | Low | High | Unclassified means runtime | Revert to treating all dependencies as hard triggers |
| Extreme thresholds set too loose | Med | Med | Choose thresholds from eval data and the first run's findings; per-build-type values; warnings visible in `status`; the evals track wrong auto-approvals (reference level zero) | Tighten the packaged default in a release |

## Observability and Testing Expectations

- **Observability:** Warnings and escalation reasons are written to the run record and surfaced by `status --json` and `verify --json`; `policy show` reports the effective policy, its source, and the empty-`protected_paths` notice.
- **Tests:** unittest-style tests on real temporary filesystems for the policy engine, every hard-trigger reason code, warn-only soft signals, tweak-versus-initiative threshold differences, the schema 1 legacy merge, tolerated legacy acceptance keys, `files_read` checking, dependency classification, sampling and the policy CLI; a test of the advisory `advise.py` tooling on synthetic reports; Gavel Eval 1 and Eval 2 re-runs with new cases per trigger and signal. Scripts stay stdlib-only.
- **Manual verification:** A human approves this initiative's specs; the maintainer may read the eval reports with `advise.py`.

## Open Questions

- None blocking. Resolved by approver feedback round 1: no packaged acceptance record, no runtime acceptance. Exact extreme threshold values per build type are chosen in Approach from eval data (owner: maintainer, medium urgency).
