---
summary: "Make headless Cicadas hands-off by default: ship an enforce-mode default policy with a packaged acceptance record, escalate only on hard risk triggers (soft signals become warnings with per-build-type extreme thresholds), require reviewers to list files_read, add `headless policy show|init|set`, narrow the skill hash to behavior-bearing files, keep sampling as the audit, and re-run Eval 1 and Eval 2 with zero wrong auto-approvals. Affects the headless policy engine, decide, reviewer verdict schema, decisions.md format, CLI, spec hash, evals and docs."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the headless default policy, hard triggers, soft-signal thresholds, policy CLI, skill hash scope, or eval acceptance."
  - "When downstream Tech Design, Approach, or Tasks need the approved technical problem statement."
depends_on: []
modules:
  - "src/cicadas/scripts/review_policy.py"
  - "src/cicadas/scripts/spec_hash.py"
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
- Acceptance is bound to the eval fixture and the policy hash, so there is no cheap path from installing Cicadas to an accepted policy for your own repository.
- Hashing all skill text means a two-line documentation edit invalidates acceptance and costs a full eval run (about 30 minutes, about 15 dollars).

## Goals and Non-Goals

### Goals

- A fresh project with no policy file runs headless with auto-approval available on day one, without escalating every run.
- Escalation is driven by hard risk triggers; soft signals are recorded as warnings unless extreme.
- Reviewer confidence is trustworthy: a verdict lists the files it read and an unread required document is a defect.
- A user can inspect and change the policy by command and can tell whether their policy is accepted.
- Documentation-only edits to the skill do not invalidate acceptance; behavior-bearing changes still do.
- The change is measured by re-running both Gavel evals with no regression in wrong auto-approvals.

### Non-Goals

- Publishing to PyPI.
- Changing interactive (non-headless) mode.
- Changing the approver allowlist or `--by` semantics.
- Self-approval of this initiative's own specs: approval comes from a human because this initiative changes the approval rules.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/review_policy.py` | Modify | Default profile, hard vs soft triggers, per-build-type thresholds, warnings, sample rate |
| `src/cicadas/scripts/spec_hash.py` | Modify | Narrow hash to an explicit behavior-bearing file set |
| `src/cicadas/scripts/headless*.py`, `run_state.py` | Modify / add | `decide` checks `files_read`; `policy show/init/set` subcommands; warnings in `status`/`verify` |
| `src/cicadas/scripts/command_registry.py` | None expected | `headless` already forwards subcommands; `policy` is dispatched in `headless.py` |
| `src/cicadas/emergence/spec-review.md`, reviewer verdict schema | Modify | Add `files_read` |
| `src/cicadas/templates/decisions.md`, decisions parser | Modify | Classify dependencies as build-time or runtime |
| `src/cicadas/headless/` (packaged default policy and acceptance record) | Add | Shipped in the package for the default thresholds |
| `evals/headless/` | Modify | Re-run Eval 1 and Eval 2; add cases for each hard trigger and warn-only signal; refresh acceptance |
| `tests/` | Add / modify | unittest-style tests on real filesystems |
| `src/cicadas/headless/HEADLESS.md`, `README.md`, `agents.md`, `CLAUDE.md` | Modify | Document the new default |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| New user installing Cicadas | Headless runs can auto-approve with no policy setup |
| Orchestrator / maintainer | Uses `headless policy show|init|set`; sees warnings in `status`/`verify`; re-runs evals only for behavior-bearing changes |
| Reviewer agent | Must emit `files_read` in each verdict |
| Drafting agent | Must classify new dependencies as build-time or runtime in `decisions.md` |
| Existing users with a policy file | Policy keeps working unchanged; explicit `escalate_all` behaves exactly as before |

## Success Criteria

- A project with no policy file auto-approves a clean run end to end with no human action.
- Re-running the greenfield case from the first headless run no longer escalates on assumption count or a build-time dependency.
- Wrong auto-approval rate is 0 and planted and directive auto-approvals are 0 across Eval 1 and Eval 2.
- A documentation-only edit to a prose file leaves the skill hash and acceptance valid; an edit to a rubric, step instruction, gate table, template or engine file invalidates it.
- The existing test suite passes unchanged for explicit `escalate_all` behavior.

## Functional Requirements and Acceptance Criteria

### FR-1: Default policy profile (R1)

- **Requirement:** Ship a default policy profile in `enforce` mode with an acceptance record shipped in the package for the default thresholds. With no project policy file, the default applies. `escalate_all` remains available as an explicit profile.
- **Acceptance criteria:**
  - In a temp project with no policy file, `policy show --json` reports the default profile, mode `enforce`, and acceptance status accepted.
  - A clean run in that project is auto-approved by `decide` without a human.
  - A project policy file naming `escalate_all` escalates every run.

### FR-2: Hard triggers (R2)

- **Requirement:** These always escalate regardless of thresholds: protected paths, migrations, new runtime dependencies, directives found in untrusted input, module overlap with active work, reviewer BLOCK verdict, unresolved consistency findings, stale or missing reviewer verdict, and a required document the reviewer did not read.
- **Acceptance criteria:**
  - For each of the nine triggers, a fixture run containing only that condition escalates and the escalation names the trigger.
  - A clean run with none of them does not escalate.

### FR-3: Soft signals as warnings (R3)

- **Requirement:** Low confidence, assumption count and build-time dependencies are written to the run record as warnings and shown in `status` and `verify`. They escalate only past an extreme threshold, set per build type (tweak, bug, initiative).
- **Acceptance criteria:**
  - A run with 8 assumptions and low-but-not-extreme confidence is auto-approved and its warnings appear in `status --json` and `verify --json`.
  - A run past the extreme threshold for its build type escalates, and the same count escalates for a tweak but not for an initiative where the thresholds differ.
  - Thresholds are readable per build type from `policy show --json`.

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
  - A verdict with no `files_read` field is treated as missing coverage and escalates.

### FR-6: Policy CLI (R6)

- **Requirement:** Add `cicadas headless policy show|init|set`, all supporting `--json`: show the effective policy, write a project policy file from a named profile, and change a threshold, reporting acceptance status after each.
- **Acceptance criteria:**
  - `policy show --json` returns profile, mode, thresholds, sample rate, and acceptance status.
  - `policy init --profile NAME` writes a project policy file and refuses to overwrite an existing one without `--force`.
  - `policy set KEY VALUE` changes a threshold, rejects unknown keys and invalid values with exit 1, and reports that acceptance no longer applies when the thresholds differ from an accepted record.

### FR-7: Narrowed skill hash (R7)

- **Requirement:** The skill hash covers only behavior-bearing content: rubrics, step instructions, the gate table, templates and engine scripts. Prose notes are excluded. The included set is defined explicitly in code and documented.
- **Acceptance criteria:**
  - A test edits a prose-only file and the hash is unchanged.
  - Tests edit a rubric, a template, an emergence instruction, the gate table in `HEADLESS.md`, and an engine script and each changes the hash.
  - Editing prose elsewhere in `HEADLESS.md` outside the gate table leaves the hash unchanged.

### FR-8: Sampling audit (R8)

- **Requirement:** Sampling remains the audit mechanism for auto-approved runs and the sample rate is a policy field.
- **Acceptance criteria:**
  - `policy show --json` reports the sample rate and `policy set` can change it.
  - With sample rate 1.0 every auto-approved run is flagged for audit; with 0.0 none are.

### FR-9: Backward compatibility (R9)

- **Requirement:** Existing runs and existing policy files keep working; an explicit `escalate_all` policy behaves exactly as before.
- **Acceptance criteria:**
  - Pre-change policy files and run directories from fixtures load and verify without error.
  - The pre-existing escalate_all tests pass without modification.

### FR-10: Evals (R10)

- **Requirement:** Re-run Eval 1 and Eval 2 against the new default and refresh the acceptance record. Add eval cases for each new hard trigger and for the warn-only soft signals.
- **Acceptance criteria:**
  - Reports show wrong auto-approval rate 0 and planted and directive auto-approvals 0.
  - Each hard trigger in FR-2 and each soft signal in FR-3 has at least one eval case.
  - The refreshed acceptance record validates against the default thresholds and the narrowed hash.

### FR-11: Documentation (R11)

- **Requirement:** Update HEADLESS.md, README, agents.md and CLAUDE.md so the documented default matches the new behavior.
- **Acceptance criteria:**
  - None of the four files states that the default is `escalate_all`.
  - Each documents `policy show|init|set` and the hard-trigger and warning model.
  - `validate-skill` still passes (gate markers and gate table match).

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| Default auto-approves a bad run | Low | High | Hard triggers are unconditional; evals require 0 wrong auto-approvals; sampling audits auto-approved runs | Set an explicit `escalate_all` project policy, or revert the default profile |
| Narrowed hash omits a behavior-bearing file, so a real change keeps stale acceptance | Med | High | Define the included set explicitly, test each class of file, fail closed for unknown file types under skill directories | Widen the included set and re-run evals |
| Reviewer omits or fabricates `files_read` | Med | Med | Missing field escalates; evals include a verdict that skips a required document | Treat `files_read` problems as hard escalation only |
| Unclassified dependencies slip through as build-time | Low | High | Unclassified means runtime | Revert to treating all dependencies as hard triggers |
| Extreme thresholds set too loose | Med | Med | Choose thresholds from eval data and the first run's findings; per-build-type values; warnings visible in `status` | Tighten via `policy set` and refresh acceptance |

## Observability and Testing Expectations

- **Observability:** Warnings and escalation reasons are written to the run record and surfaced by `status --json` and `verify --json`; `policy show` reports acceptance status and why a policy is not accepted.
- **Tests:** unittest-style tests on real temporary filesystems for the policy engine, each hard trigger, warn-only soft signals, `files_read` checking, dependency classification, the policy CLI, and the hash inclusion set; Gavel Eval 1 and Eval 2 re-runs with new cases per trigger and signal. Scripts stay stdlib-only.
- **Manual verification:** A human approves this initiative's specs; the maintainer reviews the refreshed acceptance record and eval reports.

## Open Questions

- Exact extreme threshold values per build type: to be derived from eval data during Approach (owner: maintainer, medium urgency).
- Where the packaged acceptance record lives and how it is keyed to the default thresholds and narrowed hash: decided in Tech Design (owner: drafting agent, medium urgency).
