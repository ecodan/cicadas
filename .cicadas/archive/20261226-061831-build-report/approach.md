---
summary: "Two sequential partitions: the command and its tests, then the SKILL.md instructions and docs. One final PR."
phase: "approach"
when_to_load:
  - "When starting either feature branch or checking its module scope."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/templates"
  - "tests"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Strategy"
---

# Approach: build-report

## Strategy

Build the command first and prove it on the real archives. Then change the instructions to use it. Partitions merge directly into the initiative branch; there is one final PR to `master`.

## Partitions (Feature Branches)

### Partition 1: Report command → `feat/report-command`
**Modules**: `src/cicadas/scripts/report.py`, `src/cicadas/scripts/report_evidence.py`, `src/cicadas/scripts/get_events.py`, `src/cicadas/scripts/command_registry.py`, `tests/test_report.py`, `tests/test_get_events.py`, `tests/test_cli.py`
**Scope**: Record loading, gate and stage rules, HTML page, command registration, tests (FR-1 to FR-8, FR-10).
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py report multi-harness-support --output /tmp/report.html`

#### Acceptance Criteria
- [ ] The command above exits 0 and prints `Generated: /tmp/report.html`.
- [ ] Every relative link in that page resolves on disk (including through the macOS `/tmp` symlink) to an existing file, and it links to `https://github.com/ecodan/cicadas/pull/28`.
- [ ] That page shows docs update, canon and final PR as done; code review (missing `feat/harness-registry`), Reflect (missing `feat/docs-release`) and manual verification as open; tests, lint, security review, requirement alignment and QA testing as `no record`.
- [ ] Tests shows open, not done, for `partition-acceptance` (1 of 3 partitions) and `skill-builder` (1 of 2).
- [ ] In a partly built initiative, Review, Canon and Final PR show not reached; a finished, merged tweak shows its gates and stages done.
- [ ] A new build that reuses an archived build's name shows no PR link and no final PR done.
- [ ] `report no-such-name` exits 1, prints `[ERR]` and writes nothing.
- [ ] Every folder in `.cicadas/archive/` produces a page with exit 0.
- [ ] Each false-match line in tech-design ADR-3 leaves its gate at `no record` in a test.
- [ ] A task title containing `<script>` is escaped, and the page contains no `<script` tag.
- [ ] `get-events` tests that exist today pass unchanged.
- [ ] The page reads well in light and dark mode. <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. `get_events` folder argument, folder lookup and `load`.
2. Gate table, resolvers, `combine`, stages.
3. `render`, `main`, registration.
4. Run over all archives and fix what it shows.

### Partition 2: Instructions and docs → `feat/report-docs`
**Modules**: `src/cicadas/SKILL.md`, `src/cicadas/templates/tasks.md`, `src/cicadas/templates/tweaklet.md`, `src/cicadas/templates/buglet.md`, `src/cicadas/README.md`, `README.md`, `CLAUDE.md`, `release-notes.md`, `tests/test_templates.py`
**Scope**: Completion steps, skip marker, one gate per task line, command rows, docs (FR-9).
**Dependencies**: Requires Partition 1, and PR 30 on `master`

#### Artifact Type
library

#### How to Run
- start: none; the output is documentation. Check with `python3 src/cicadas/scripts/cicadas.py validate-skill src/cicadas`.

#### Acceptance Criteria
- [ ] In `SKILL.md`, both the initiative steps and the tweak/bug steps contain `cicadas.py report`, after `archive` and before the commit.
- [ ] `SKILL.md` tells the agent to link to the page and keep the message short, and to generate the page again after the merge; it documents `skipped: reason`.
- [ ] `templates/tasks.md`, `tweaklet.md` and `buglet.md` each say to give every gate its own task line.
- [ ] `validate-skill src/cicadas` exits 0 and `tests/test_templates.py` passes.

#### Implementation Steps
1. Add the `SKILL.md` text.
2. Add the gate instruction to the three templates, with a test.
3. Update the docs and release notes.

## Sequencing

Partition 2 documents the finished command, so it waits for Partition 1.

```mermaid
graph LR
    P1[feat/report-command] --> P2[feat/report-docs]
```

### Partitions DAG

```yaml partitions
- name: feat/report-command
  modules: [src/cicadas/scripts/report.py, src/cicadas/scripts/report_evidence.py, src/cicadas/scripts/get_events.py, src/cicadas/scripts/command_registry.py, tests/test_report.py, tests/test_get_events.py, tests/test_cli.py]
  depends_on: []

- name: feat/report-docs
  modules: [src/cicadas/SKILL.md, src/cicadas/templates/tasks.md, src/cicadas/templates/tweaklet.md, src/cicadas/templates/buglet.md, src/cicadas/README.md, README.md, CLAUDE.md, release-notes.md, tests/test_templates.py]
  depends_on: [feat/report-command]
```

## Migrations & Compat

None. The command is new, `get_events` gains an optional argument, and old archives are read as they are.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Evidence is read too generously and shows a false "done" | Leading-instruction rule, coverage by heading, merges tied to this build; the run over all archives is reviewed by hand |
| The `SKILL.md` wording guard rejects the new text until PR 30 lands | Start Partition 2 after merging `master` with PR 30 |
| Other branches (`final-pr-only-default`, `open-pr-failures`) may edit `SKILL.md` or the PR steps | Keep edits small; merge `master` before finishing Partition 2 |

## Alternatives Considered

- **One partition:** possible, but it would mix an instruction change that agents follow with the code review of the command.
- **Extend `history.py`:** it summarizes all archives and its folder-name parser is wrong for most of them; sharing it would widen the change.
- **Generate the page inside `archive`:** couples archiving to rendering, so a report defect could affect archiving.
