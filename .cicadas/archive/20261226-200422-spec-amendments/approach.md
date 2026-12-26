---
summary: "Three sequential partitions: amendments and kickoff, then the final check in the report and open-pr, then instructions. One final PR."
phase: "approach"
when_to_load:
  - "When starting a feature branch or checking its module scope."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/emergence"
  - "src/cicadas/companions/cicadas-pr-prep"
  - "tests"
index:
  strategy: "## Strategy"
  partitions_feature_branches: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  risks_mitigations: "## Risks & Mitigations"
next_section: "Strategy"
---

# Approach: spec-amendments

## Strategy

Build the mechanism, then what reads it, then the instructions that tell agents to use it. Partitions merge directly into the initiative branch; there is one pull request to `master`.

## Partitions (Feature Branches)

### Partition 1: Amendments → `feat/amend-command`
**Modules**: `src/cicadas/scripts/amendments.py`, `src/cicadas/scripts/amend.py`, `src/cicadas/scripts/kickoff.py`, `src/cicadas/scripts/prune.py`, `src/cicadas/scripts/abort.py`, `src/cicadas/scripts/command_registry.py`, `tests/test_amend.py`, `tests/test_kickoff.py`, `tests/test_prune.py`, `tests/test_abort.py`
**Scope**: Saved originals, the command, the comparison (FR-1 to FR-3).
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py amend --help`

#### Acceptance Criteria
- [ ] `tests/test_amend.py` passes and covers a line, paragraphs, a table, a code block, a list item, an addition and a replacement; after each, `--check` exits 0.
- [ ] Each of these makes `--check` exit 1: rewording a line, editing `requirements.md`, hiding prose in the Amendments section, removing or rewriting a committed entry, editing a committed saved copy, deleting and re-adding it, and removing `original/`.
- [ ] Kickoff writes `original/` for an initiative and not for a tweak or bug.

#### Implementation Steps
1. Parsing and comparison.
2. Adding entries and the command.
3. Kickoff and prune.

### Partition 2: Final check → `feat/final-check`
**Modules**: `src/cicadas/scripts/build_record.py`, `src/cicadas/scripts/report_changes.py`, `src/cicadas/scripts/report_view.py`, `src/cicadas/scripts/report.py`, `src/cicadas/scripts/open_pr.py`, `tests/test_build_record.py`, `tests/test_report_changes.py`, `tests/test_report.py`, `tests/test_open_pr.py`
**Scope**: The record, the report section, the Markdown form, the refusals (FR-4 to FR-6).
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py report spec-amendments --changes`

#### Acceptance Criteria
- [ ] A test build with an unrecorded difference, a loosened requirement and a design change shows them in the FR-5 order.
- [ ] "Built as requested" is absent when the check is missing, out of date, or the comparison fails.
- [ ] `open-pr` exits 1 for a silent edit and for an unmet requirement, and 0 with a warning for a self-check.
- [ ] Every folder in `.cicadas/archive/` still produces a page.
- [ ] The section reads well in light and dark mode. <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. Record. 2. Join and Markdown. 3. Page. 4. `open-pr`.

### Partition 3: Instructions → `feat/one-way-specs`
**Modules**: `src/cicadas/SKILL.md`, `src/cicadas/implementation.md`, `src/cicadas/emergence`, `src/cicadas/headless/HEADLESS.md`, `src/cicadas/templates`, `src/cicadas/companions/cicadas-pr-prep`, `src/cicadas/README.md`, `src/cicadas/scripts/archive.py`, `src/cicadas/scripts/create_lifecycle.py`, `src/cicadas/scripts/tutorial.py`, `README.md`, `HOW-TO.md`, `CLAUDE.md`, `agents.md`, `release-notes.md`, `tests/test_pr_prep.py`, `tests/test_templates.py`
**Scope**: Reflect, code review, the final check, who approves, canon, PR prep, docs (FR-6 to FR-9).
**Dependencies**: Requires Partition 2

#### Artifact Type
library

#### How to Run
- start: none; check with `python3 src/cicadas/scripts/cicadas.py validate-skill src/cicadas`

#### Acceptance Criteria
- [ ] `tests/test_templates.py` fails if an instruction file again says to update specs before every commit, or contains `[Reflect Gap]`.
- [ ] `SKILL.md` runs `final-check.md` before canon in the completion steps and lists the `amend` command.
- [ ] `pr_prep.py verdict` blocks on an unmet requirement in the saved check and notes a self-check.
- [ ] `SKILL.md` and the PR prep skill tell the agent to put the output of `report NAME --changes` in the pull request description.
- [ ] `validate-skill src/cicadas` exits 0.

#### Implementation Steps
1. Core rules. 2. `final-check.md`. 3. PR prep. 4. Docs.

## Sequencing

Each partition uses the one before it: the report reads amendments, and the instructions name finished commands.

```yaml partitions
- name: feat/amend-command
  modules: [src/cicadas/scripts/amendments.py, src/cicadas/scripts/amend.py, src/cicadas/scripts/kickoff.py, src/cicadas/scripts/prune.py, src/cicadas/scripts/abort.py, src/cicadas/scripts/command_registry.py, tests]
  depends_on: []
- name: feat/final-check
  modules: [src/cicadas/scripts/build_record.py, src/cicadas/scripts/report_changes.py, src/cicadas/scripts/report_view.py, src/cicadas/scripts/report.py, src/cicadas/scripts/open_pr.py, tests]
  depends_on: [feat/amend-command]
- name: feat/one-way-specs
  modules: [src/cicadas/SKILL.md, src/cicadas/implementation.md, src/cicadas/emergence, src/cicadas/headless/HEADLESS.md, src/cicadas/templates, src/cicadas/companions/cicadas-pr-prep, src/cicadas/README.md, src/cicadas/scripts/archive.py, src/cicadas/scripts/create_lifecycle.py, src/cicadas/scripts/tutorial.py, README.md, HOW-TO.md, CLAUDE.md, agents.md, release-notes.md, tests]
  depends_on: [feat/final-check]
```

## Risks & Mitigations

| Risk | Mitigation |
|---|---|
| The check raises false alarms | Ignore formatting-only differences; test every block type |
| Old instructions survive in one file | A test scans all instruction files |
| Builds already underway have no saved copy | They keep working and the report says so |
