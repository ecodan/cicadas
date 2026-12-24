---
summary: "Execution plan for global install across three partitions: feat/package-wheel (FR-1, FR-5), feat/install-skill-command (FR-2, FR-3) and feat/docs-release (FR-4, FR-6), ending with the initiative boundary (canon, archive, PR to master). Packaging and install-skill run in parallel; docs-release runs after both."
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
  - "pyproject.toml"
  - "src/cicadas/_cli.py"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/cicadas.py"
  - "README.md"
index:
  partition_one: "## Partition: feat/package-wheel"
  partition_two: "## Partition: feat/install-skill-command"
  partition_three: "## Partition: feat/docs-release"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/package-wheel"
---

# Tasks: packaging-global-install

## Partition: feat/package-wheel

- [x] Spike the hatchling build: build a wheel, list its contents and settle include and exclude rules so the skill is in and tests/, evals/ and .cicadas/ are out (FR-1) <!-- id: 1 -->
- [x] Add `build-system`, `[project.scripts] cicadas = "cicadas._cli:main"` and wheel configuration to `pyproject.toml`, keeping the version at its current value for now (FR-1) <!-- id: 2 -->
- [x] Add `src/cicadas/__init__.py` and `src/cicadas/_cli.py` that puts `scripts/` on sys.path and returns `cicadas.main()` (FR-1) <!-- id: 3 -->
- [x] Add `package_version()` to `scripts/utils.py` using importlib.metadata with a pyproject fallback and `unknown` last resort (FR-5) <!-- id: 4 -->
- [x] Add the `--version` flag to `cicadas.py`, printing `cicadas <version>` and exiting 0, without changing other behavior (FR-5) <!-- id: 5 -->
- [x] Write `tests/test_packaging.py`: wheel contents test, clean-venv smoke test running `--version`, `init`, `status` and `headless configure`; skip with a reason if the backend is unavailable (FR-1, FR-5) <!-- id: 6 -->
- [x] Run the full existing suite and ruff; confirm `python src/cicadas/scripts/cicadas.py status` still works from the checkout (FR-1) <!-- id: 7 -->

## Partition: feat/install-skill-command

- [x] Create `scripts/install_skill.py` with the agent table, destination resolution honoring HOME and CODEX_HOME, and validation of all agent names before any write (FR-2) <!-- id: 10 -->
- [x] Implement copy install with stage-then-rename, `__pycache__` ignored, and the `.cicadas-install.json` stamp (FR-2) <!-- id: 11 -->
- [x] Implement the decision table: unchanged, outdated, `--update`, foreign directory or symlink, `--force` (FR-2) <!-- id: 12 -->
- [x] Implement `--link`, `--dest`, `--dry-run`, text and `--json` reporting (FR-2) <!-- id: 13 -->
- [x] Implement cursor handling: require `--project`, write `.cursor/rules/cicadas.mdc` as a copy of SKILL.md, skip with a note under `all` (FR-2) <!-- id: 14 -->
- [x] Implement `--uninstall` that removes only stamped installs and links to the current source, reporting others as skipped (FR-3) <!-- id: 15 -->
- [x] Register `install-skill` in `command_registry.py` and confirm it appears in `cicadas --help` (FR-2) <!-- id: 16 -->
- [x] Write `tests/test_install_skill.py` on real temp HOME directories covering every decision-table row, all agents, CODEX_HOME, dry-run, json, unknown agent exit 1 and uninstall (FR-2, FR-3) <!-- id: 17 -->
- [x] Run the full existing suite and ruff (FR-2) <!-- id: 18 -->

## Partition: feat/docs-release

- [x] Add the PATH note near the top of `src/cicadas/SKILL.md` without rewriting existing instructions (FR-4) <!-- id: 20 -->
- [x] Add the same PATH note near the top of `src/cicadas/headless/HEADLESS.md`; update the headless marker test only if it requires it (FR-4) <!-- id: 21 -->
- [x] Confirm `validate-skill src/cicadas` and the headless marker test pass (FR-4) <!-- id: 22 -->
- [x] Add the README first-project quick start (install, install-skill, init, start an initiative, headless pointer) before the Installation section and describe `install.sh` as the per-project alternative (FR-6) <!-- id: 23 -->
- [x] Bump the version to 1.3.0 in `pyproject.toml` and README and add the 1.3.0 entry to `release-notes.md` (FR-6) <!-- id: 24 -->
- [x] Add a version-consistency test across pyproject, README and release notes (FR-6) <!-- id: 25 -->
- [x] Run the end-to-end acceptance sequence from the brief in a clean venv with an empty temporary HOME: `--version` prints 1.3.0, init and status, install-skill for claude-code and codex, second run changes nothing, uninstall, `--agent bogus` exits 1, `headless configure` works (FR-1, FR-2, FR-3, FR-5) <!-- id: 26 -->
- [x] Run the full suite and ruff on the merged initiative branch (FR-6) <!-- id: 27 -->

## Initiative Boundary

- [x] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/packaging-global-install -> master and await merge approval before continuing <!-- id: 100 -->
