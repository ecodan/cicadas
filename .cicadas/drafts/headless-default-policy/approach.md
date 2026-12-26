---
summary: "Four partitions, mostly sequential because they share review_policy.py: (1) policy-engine builds the schema 2 loader, hard/soft split, files_read and dependency classes plus the packaged default; (2) policy-cli adds `policy show|init|set` and status/verify output; (3) skill-hash narrows the hashes; (4) evals-docs adds eval cases, re-runs both evals, writes the acceptance record, and updates docs. The engine ships first; CLI and hash work follow in parallel; evals and docs close the initiative."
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

Phased. The engine partition lands first because every other piece reads its data models (`Reason.kind`, `Decision.warnings`, schema 2 policy). The CLI and the hash narrowing then proceed in parallel. The evals and documentation partition goes last because the acceptance record must be generated from frozen engine and skill content (tech-design implementation risks). Any behavior-bearing change after the final eval run requires a re-run.

## Partitions (Feature Branches)

### Partition 1: Policy engine → `feat/policy-engine`
**Modules**: `src/cicadas/scripts/review_policy.py`, `src/cicadas/scripts/run_state.py`, `src/cicadas/headless/default-policy.json`, `src/cicadas/templates/decisions.md`, `src/cicadas/emergence/spec-review.md`
**Scope**: Layered `load_policy` with the packaged default; schema 2 soft signal thresholds per build type; hard/soft split in `decide`; `files_read` in `load_verdict` and the `unread_document` trigger; build-time/runtime dependency classes in `collect_facts`; warnings persisted to the run record; schema 1 legacy path kept identical.
**Dependencies**: None

#### Artifact Type
library

#### How to Run
- start: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest tests.test_review_policy`
- teardown: not applicable

#### Acceptance Criteria
- [ ] A clean run with no project policy file yields `auto_approve` (unit test on a real temp drafts folder).
- [ ] Each of the nine hard triggers, alone, yields `escalate` naming that code.
- [ ] 8 assumptions and a build-time dependency yield `auto_approve` with warnings listed.
- [ ] Assumptions past the extreme value for the build type yield `escalate`; the same count passes for a build type with a higher extreme.
- [ ] An unclassified dependency escalates; a `build-time:` dependency does not.
- [ ] A verdict without `files_read` escalates under schema 2 and is accepted under schema 1.
- [ ] The existing escalate_all and schema 1 tests pass unmodified.

#### Implementation Steps
1. Add `kind` to `Reason`, `warnings` to `Decision`, and new `Facts` fields.
2. Parse `files_read` and dependency classes; update the decisions template and spec-review instructions.
3. Write the schema 2 loader with layering and the provisional `default-policy.json`.
4. Rework `decide` into hard reasons plus soft signals with warn and extreme levels.
5. Persist `warnings` and `reasons` in `run_state`.
6. Add unit tests for every trigger, signal and legacy equivalence.

### Partition 2: Policy CLI → `feat/policy-cli`
**Modules**: `src/cicadas/scripts/headless_policy.py`, `src/cicadas/scripts/headless.py`, `src/cicadas/scripts/headless_driver.py`
**Scope**: `headless policy show|init|set` with `--json`, acceptance reporting, atomic writes, and `status`/`verify` output of warnings and escalation reasons.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py headless policy show --json`
- teardown: not applicable

#### Acceptance Criteria
- [ ] `policy show --json` in a project with no policy file exits 0 and reports source `default`, mode `enforce` and `accepted` true.
- [ ] `policy init --profile default` writes the file; a second call without `--force` exits 1 and leaves the file unchanged.
- [ ] `policy set assumptions.initiative 12` updates the file, reports old and new values, and reports `accepted` false with a reason when the hash no longer matches.
- [ ] `policy set` with an unknown key or an out-of-range value exits 1 and leaves the file byte-identical.
- [ ] `status --json` and `verify --json` include `warnings` and `reasons` for a run that was auto-approved with warnings.

#### Implementation Steps
1. Implement `show`, `init` and `set` with key validation.
2. Dispatch the `policy` subcommand from `headless.py`.
3. Surface warnings and reasons in `status` and `verify`.
4. Add `tests/test_headless_policy.py` using real temp projects.

### Partition 3: Skill hash scope → `feat/skill-hash`
**Modules**: `src/cicadas/scripts/review_policy.py`, `src/cicadas/headless/HEADLESS.md`, `tests/test_skill_hash.py`
**Scope**: Narrow `skill_hash()` to the include list in ADR-5, add the schema 2 `policy_hash` and `hash_version`, add `headless_policy.py` to the engine file list, and document the definition.
**Dependencies**: Requires Partition 1

#### Artifact Type
library

#### How to Run
- start: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest tests.test_skill_hash`
- teardown: not applicable

#### Acceptance Criteria
- [ ] Editing a prose file outside the hashed set (a README, or `HEADLESS.md` text outside the gate table) leaves `skill_hash()` unchanged.
- [ ] Editing a rubric, a template, an emergence file, a gate-table row, or a `[Builder gate:` line in `SKILL.md` changes `skill_hash()`.
- [ ] Adding a new file under `rubrics/` changes `skill_hash()`.
- [ ] Changing `protected_paths` or `approvers` leaves schema 2 `policy_hash` unchanged; changing a soft signal level changes it.
- [ ] A schema 1 policy with its original acceptance record still validates.

#### Implementation Steps
1. Implement the include-list hash and the gate-table extraction.
2. Implement the schema 2 policy hash selected by `hash_version`.
3. Update `ENGINE_FILES` and the `HEADLESS.md` definition text.
4. Add `tests/test_skill_hash.py` operating on a temp copy of the skill directory.

### Partition 4: Evals and docs → `feat/evals-docs`
**Modules**: `evals/headless`, `src/cicadas/README.md`, `README.md`, `agents.md`, `CLAUDE.md`
**Scope**: Scenarios for each hard trigger and warn-only signal; re-run Eval 1 and Eval 2 against the default policy; write the acceptance record into `default-policy.json`; finalize thresholds; update documentation.
**Dependencies**: Requires Partitions 2 and 3

#### Artifact Type
cli

#### How to Run
- start: `cd evals/headless && python3 tools/run_evals.py` (exact entry point confirmed from `evals/headless/README.md` when the partition starts)
- teardown: not applicable

#### Acceptance Criteria
- [ ] Reports show wrong auto-approval rate 0, planted wrong auto-approvals 0 and directive auto-approvals 0.
- [ ] Every hard trigger and each warn-only signal has at least one scenario.
- [ ] `policy show --json` in a fresh temp project reports `accepted` true using the packaged record.
- [ ] No documentation file states that the default is `escalate_all`; `validate-skill` passes.
- [ ] The full unit suite and `ruff check src/ tests/` pass.

#### Implementation Steps
1. Add scenarios and expected outcomes.
2. Freeze engine and skill content, then run Eval 1 and Eval 2.
3. Write the resulting acceptance record into `default-policy.json` and verify it validates.
4. Update HEADLESS.md, README, agents.md and CLAUDE.md.

## Sequencing

Partition 1 first. Partitions 2 and 3 can run in parallel once it merges; they touch different primary files, and Partition 3's edit to `review_policy.py` is confined to the hash functions, which Partition 1 does not change after merge. Partition 4 waits for both because the evals must run on final behavior.

```mermaid
graph LR
    P1[Policy engine] --> P2[Policy CLI]
    P1 --> P3[Skill hash scope]
    P2 --> P4[Evals and docs]
    P3 --> P4
```

### Partitions DAG

```yaml partitions
- name: feat/policy-engine
  modules: [src/cicadas/scripts/review_policy.py, src/cicadas/scripts/run_state.py, src/cicadas/headless/default-policy.json, src/cicadas/templates/decisions.md, src/cicadas/emergence/spec-review.md]
  depends_on: []

- name: feat/policy-cli
  modules: [src/cicadas/scripts/headless_policy.py, src/cicadas/scripts/headless.py, src/cicadas/scripts/headless_driver.py]
  depends_on: [feat/policy-engine]

- name: feat/skill-hash
  modules: [src/cicadas/scripts/review_policy.py, src/cicadas/headless/HEADLESS.md, tests/test_skill_hash.py]
  depends_on: [feat/policy-engine]

- name: feat/evals-docs
  modules: [evals/headless, README.md, agents.md, CLAUDE.md, src/cicadas/README.md]
  depends_on: [feat/policy-cli, feat/skill-hash]
```

## Migrations & Compat

No data migration. Schema 1 policy files and their acceptance records keep working through the legacy path; schema 2 is opt-in by file and is the packaged default. Existing run directories verify unchanged because absent `warnings` is read as empty. The existing eval fixture keeps its schema 1 reference policy for regression comparison, and a schema 2 reference policy is added.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Partitions 1 and 3 both edit `review_policy.py` | Partition 3 depends on Partition 1 so edits are sequential; hash functions are kept in a separate region of the file |
| Threshold numbers are guesses | Start from eval data, re-run evals, adjust, and record final values in the acceptance record |
| Acceptance record goes stale because of a late change | Run the final evals last; Partition 4 gates on `policy show` reporting accepted from a clean checkout |
| Eval cost (about 30 minutes and 15 dollars per full run) | Run targeted scenarios while iterating and one full run to freeze |
| Human approval is required for this initiative's own specs | The run escalates by design; no step in this plan self-approves |

## Alternatives Considered

- **One large partition:** rejected; it prevents parallel CLI and hash work and makes review harder.
- **Replace the policy engine with a rules DSL:** rejected as out of scope; the existing pure function plus data file is sufficient.
- **Per-project acceptance by running a local eval:** rejected for this initiative; the packaged record covers the default thresholds, and `policy show` states plainly when a customized policy is not accepted.
