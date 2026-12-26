---
summary: "Two sequential partitions. The first adds the cicadas-pr-prep companion with its script and tests. The second teaches the installers about companion skills, adds the instruction pointers and docs, and does the dry run. One final PR from the initiative branch, as lifecycle.json states."
phase: "approach"
when_to_load:
  - "When starting a feature branch or reviewing partition scope and order."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/companions"
  - "src/cicadas/scripts/install_skill.py"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Strategy"
---

# Approach: PR Prep Skill

## Strategy

Build the skill first, since it is useful by path alone. Then ship it. Start after `open-pr-failures` has merged, because the final command uses `open-pr --title`.

## Partitions (Feature Branches)

### Partition 1: PR prep companion → `feat/pr-prep-companion`
**Modules**: `src/cicadas/companions/cicadas-pr-prep`, `tests/test_pr_prep.py`, `tests/test_headless_skill.py` (removes a test that fails on any wording change; the same edit as in `open-pr-failures`)
**Scope**: The companion `SKILL.md` and `pr_prep.py` with all six commands (FR-2 to FR-8).
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/companions/cicadas-pr-prep/scripts/pr_prep.py check`

#### Acceptance Criteria
- [ ] `cicadas.py validate-skill src/cicadas/companions/cicadas-pr-prep` exits 0
- [ ] `tests/test_pr_prep.py` covers foreign commits, base conflicts, uncommitted files, conflict markers, and stale, missing, inherited and archived reviews on real repositories
- [ ] Tests cover every attribution row, including removal of the temporary worktree after a failure
- [ ] Tests show LCOV and Cobertura inputs give the same covered count and uncovered lines
- [ ] Tests cover every row of the verdict table, and a commit made after the evidence turns READY into NOT READY
- [ ] Tests cover `feat/`, `initiative/`, `fix/`, `tweak/` and a branch with no initiative
- [ ] The generated page contains no `src=`, `href=` or `url(`, and a `<script>` tag in the evidence appears escaped
- [ ] `git status --porcelain` is identical before and after `check`, `gate` and `verdict` in the tests
- [ ] The full test suite passes

#### Implementation Steps
1. `check`, then the evidence file with `gate`, `coverage` and `record`.
2. `verdict` and `page`.
3. `SKILL.md`.

### Partition 2: Companion install and pointers → `feat/companion-install`
**Modules**: `src/cicadas/scripts/install_skill.py`, `install.sh`, `src/cicadas/SKILL.md`, `src/cicadas/implementation.md`, `src/cicadas/README.md`, `README.md`, `CLAUDE.md`, `agents.md`, `docs/cicadas-user-manual.md`, `docs/cicadas-method-general.md`, `release-notes.md`, `tests/test_install_skill.py`, `tests/test_install_script.py`, `tests/test_packaging.py`
**Scope**: The companion mechanism in both installers, the pointers, the docs and the dry run (FR-1, FR-9).
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py install-skill --agent claude-code --dry-run`

#### Acceptance Criteria
- [ ] Tests show install places both skills, `--uninstall` removes both, and a folder Cicadas did not create stays
- [ ] Tests show a main-only install gains the companion with and without `--update`, and `--doctor` reports `missing` before that
- [ ] A test with an invented second companion passes for install, update, doctor and uninstall
- [ ] The installed main copy has no `companions/` folder, and both installed copies pass `validate-skill`
- [ ] Tests show `install.sh` links the companion on install and on `--update`, and leaves a folder or link it did not create alone
- [ ] Tests show plain `--force` leaves a foreign companion folder alone, and legacy handling covers the companion
- [ ] The wheel test finds the companion's `SKILL.md` and script
- [ ] A test finds the pointer in `SKILL.md` and `implementation.md`, and no reference to the skill in `open_pr.py`
- [ ] The full test suite passes
- [ ] A dry run on this branch prints a verdict and yields a description a person finds usable <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. `install_skill.py`, then `install.sh`, with tests.
2. Pointers and docs.
3. Dry run.

## Sequencing

Partition 2 needs a real companion to install, so it follows Partition 1. After Partition 1 the repository works and the skill can be used by path.

```mermaid
graph LR
    P1[pr-prep-companion] --> P2[companion-install]
```

### Partitions DAG

```yaml partitions
- name: feat/pr-prep-companion
  modules: [src/cicadas/companions/cicadas-pr-prep, tests/test_pr_prep.py]
  depends_on: []

- name: feat/companion-install
  modules: [src/cicadas/scripts/install_skill.py, install.sh, src/cicadas/SKILL.md, src/cicadas/implementation.md, src/cicadas/README.md, README.md, CLAUDE.md, agents.md, docs/cicadas-user-manual.md, docs/cicadas-method-general.md, release-notes.md, tests/test_install_skill.py, tests/test_install_script.py, tests/test_packaging.py]
  depends_on: [feat/pr-prep-companion]
```

## Migrations & Compat

No data migration. People with only the main skill get the companion on their next `install-skill` run. JSON consumers may see extra rows, marked by `skill`.

## Risks & Mitigations
| Risk | Mitigation |
|------|------------|
| `SKILL.md`, `README.md` or release notes conflict with `open-pr-failures` | Start after it merges; pointers are short |
| The script grows past its purpose | Six commands, no configuration file, two coverage formats |
| Existing installer tests break on extra rows | They run with an empty companion tuple; new tests cover the set |

## Alternatives Considered

- **Installer first:** it would ship a mechanism with nothing to install.
- **Three partitions, with docs apart:** the pointers are a few lines and belong with the change that makes the skill installable.
- **Extending `open-pr`:** the source asks for a separate, advisory skill.
