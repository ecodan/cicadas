---
summary: "Three partitions: feat/package-wheel (hatchling build, console entry shim, --version, package_version helper), feat/install-skill-command (new install_skill.py plus registry entry) and feat/docs-release (PATH notes, README quick start, release notes, version bump). The first two run in parallel in separate worktrees on disjoint modules; docs-release follows both. The deliverable is a CLI plus packaging, verified by tests on real temp dirs, a real wheel and a clean venv."
phase: "approach"
when_to_load:
  - "When starting registered feature branches or reviewing partition scope, sequencing, and dependencies."
  - "When deciding what work can proceed in parallel and what must wait."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "pyproject.toml"
  - "src/cicadas/_cli.py"
  - "src/cicadas/scripts/cicadas.py"
  - "src/cicadas/scripts/utils.py"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/command_registry.py"
  - "README.md"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Alternatives Considered"
---

# Approach: packaging-global-install

## Strategy

Phased with two parallel branches. First, packaging and install-skill proceed independently on disjoint files: packaging owns `pyproject.toml`, `_cli.py`, `__init__.py`, `cicadas.py` and the shared `package_version()` helper in `utils.py`; install-skill owns `install_skill.py`, its tests and the registry entry, and calls `package_version()` through a small import (stubbed locally until the packaging branch merges into the initiative branch). Documentation and release metadata come last because they describe the final behavior and the version bump must be consistent. Each partition leaves the repository working and the existing suite green.

## Partitions (Feature Branches)

### Partition 1: Package wheel and version → `feat/package-wheel`
**Modules**: `pyproject.toml`, `src/cicadas/__init__.py`, `src/cicadas/_cli.py`, `src/cicadas/scripts/cicadas.py`, `src/cicadas/scripts/utils.py`
**Scope**: hatchling build-system, `[project.scripts] cicadas`, wheel include and exclude rules (whole skill in; tests, evals, `.cicadas` out), `_cli.py` shim, `package_version()` with metadata then pyproject fallback, `cicadas --version`.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `cicadas --version` (after `pip install` of the built wheel in a clean venv)
- teardown: remove the temporary virtualenv

#### Acceptance Criteria
- [ ] `python -m build --wheel` (or `uv build`) succeeds and the wheel lists SKILL.md, implementation.md, emergence/, templates/, rubrics/, headless/, scripts/hooks and scripts, and no path beginning tests/, evals/ or .cicadas/
- [ ] In a clean venv with the wheel installed, `cicadas --version` exits 0 and prints 1.3.0 once the version bump has landed (prints the pyproject version before then)
- [ ] In a fresh git repository, `cicadas init` then `cicadas status` exit 0, and `cicadas headless configure` runs
- [ ] `python src/cicadas/scripts/cicadas.py --version` exits 0 from a checkout
- [ ] The existing test suite passes unchanged

#### Implementation Steps
1. Spike the hatchling build and inspect wheel contents; settle the include and exclude configuration.
2. Add `__init__.py` and `_cli.py`; wire `[project.scripts]`.
3. Add `package_version()` to `utils.py` and the `--version` flag in `cicadas.py`.
4. Write `tests/test_packaging.py` (wheel contents, clean-venv smoke test, skipped with a reason if the backend is unavailable offline).
5. Run the full suite and ruff.

### Partition 2: install-skill command → `feat/install-skill-command`
**Modules**: `src/cicadas/scripts/install_skill.py`, `src/cicadas/scripts/command_registry.py`
**Scope**: target resolution for the five agents honoring HOME and CODEX_HOME, copy with stage-then-rename, stamp file, link mode, update, force, dry-run, json, uninstall, cursor rule file, decision table, registry entry.
**Dependencies**: None (uses `package_version()`; falls back to a local stub until Partition 1 merges)

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py install-skill --agent claude-code --dry-run`
- teardown: delete the temporary HOME directory used for the run

#### Acceptance Criteria
- [ ] With HOME set to an empty temp dir, `install-skill --agent claude-code,codex` exits 0 and each target holds SKILL.md, emergence/, rubrics/, headless/ and `.cicadas-install.json`
- [ ] A second identical run exits 0, reports `unchanged` for each agent and leaves file contents and modification times unchanged
- [ ] `--uninstall` removes both stamped folders and exits 0; an unstamped directory at a target is left in place and reported skipped
- [ ] With CODEX_HOME set, the codex install lands under it
- [ ] `--agent bogus` exits 1 and the output lists the supported agents; `--agent cursor` without `--project` exits 1
- [ ] `--agent cursor --project` writes `.cursor/rules/cicadas.mdc` identical to SKILL.md
- [ ] Every row of the tech-design decision table (absent, same, older stamped, foreign directory, foreign symlink, with and without `--update` and `--force`) has a passing test
- [ ] `--dry-run` writes nothing and `--json` output parses as one JSON object

#### Implementation Steps
1. Implement agent table, destination resolution and input validation (all names validated before any write).
2. Implement copy install with stamp, stage-then-rename and the decision table.
3. Implement link mode, update, force and uninstall.
4. Implement dry-run, text and JSON reporting; cursor handling.
5. Register the subcommand in `command_registry.py`.
6. Write `tests/test_install_skill.py` using real temp directories and subprocess runs.

### Partition 3: Docs, instructions and release → `feat/docs-release`
**Modules**: `README.md`, `release-notes.md`, `src/cicadas/SKILL.md`, `src/cicadas/headless/HEADLESS.md`, `pyproject.toml`
**Scope**: PATH note near the top of SKILL.md and HEADLESS.md, README first-project quick start before the Installation section, `install.sh` described as the per-project alternative, release-notes entry, version 1.3.0 in pyproject and README, version consistency test.
**Dependencies**: Requires Partition 1 and Partition 2

#### Artifact Type
library

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py validate-skill src/cicadas`
- teardown: none

#### Acceptance Criteria
- [ ] SKILL.md and HEADLESS.md each contain the PATH note in their opening section and no other existing instruction text is changed
- [ ] `validate-skill src/cicadas` exits 0 and the headless gate-marker test passes
- [ ] The README Quick Start heading appears before the Installation heading and includes install, install-skill, init, start an initiative and the headless pointer
- [ ] README and pyproject both state 1.3.0 and release-notes.md has a 1.3.0 entry, checked by a test
- [ ] The full suite and the wheel-based acceptance checks from the brief pass on the merged initiative branch

#### Implementation Steps
1. Add the PATH notes and adjust the marker test only if needed.
2. Write the README quick start and reframe `install.sh`.
3. Bump the version and add the release notes.
4. Add the version-consistency test; run the full suite, ruff, and the end-to-end acceptance sequence.

## Sequencing

Partitions 1 and 2 are independent and run in parallel, each in its own worktree. Partition 3 waits for both, then the initiative branch is verified end to end.

```mermaid
graph LR
    P1[Package wheel] --> P3[Docs and release]
    P2[install-skill] --> P3
```

### Partitions DAG

```yaml partitions
- name: feat/package-wheel
  modules: [pyproject.toml, src/cicadas/_cli.py, src/cicadas/scripts/cicadas.py, src/cicadas/scripts/utils.py]
  depends_on: []

- name: feat/install-skill-command
  modules: [src/cicadas/scripts/install_skill.py, src/cicadas/scripts/command_registry.py]
  depends_on: []

- name: feat/docs-release
  modules: [README.md, release-notes.md, src/cicadas/SKILL.md, src/cicadas/headless/HEADLESS.md]
  depends_on: [feat/package-wheel, feat/install-skill-command]
```

## Migrations & Compat

No data migration. Existing checkouts and `install.sh` users see no change. Anyone who already symlinked `~/.claude/skills/cicadas` to a checkout keeps working; `install-skill` reports that path as a foreign symlink and skips it unless `--force` is passed.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Wheel omits non-Python files or includes unwanted dirs | Wheel content test in Partition 1; spike first |
| Scripts rely on checkout-relative paths and fail when installed | Clean-venv smoke test runs init, status, headless configure and validate-skill |
| Both parallel branches edit `utils.py` or the registry | Module ownership is disjoint; Partition 2 only imports `package_version()` |
| Build tests need network for hatchling | Tests skip with an explicit reason; run once online before merge |
| Version strings drift | Consistency test across pyproject, README and release notes |

## Alternatives Considered

- A single branch for everything: rejected because the work divides cleanly and parallel review is cheaper.
- Rewriting scripts into a deep package with relative imports: rejected as out of scope and risky for direct script execution.
- Downloading the skill from GitHub in install-skill, as `install.sh` does: rejected because it needs network and can drift from the installed version.
- Merging docs into each feature branch: rejected because the version bump and quick start must reflect the final command behavior and would conflict across branches.
