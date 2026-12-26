---
summary: "Execution plan for four sequential partitions: feat/harness-registry (registry, vendor verification, consistency tests), feat/install-resolution (registry-driven resolution, grouping, project scope, Cursor and Codex corrections), feat/detect-doctor (detect, doctor, strict exit code, legacy removal), feat/docs-release (README table, equality test, release notes). Each partition is merged directly into the initiative branch after Code Review (feature PRs are off in lifecycle.json), and the initiative ends with canon synthesis, archive, and a PR to master. Every FR from the technical brief is referenced by at least one task."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state for the multi-harness installer."
  - "When checking partition progress, PR boundaries, or execution sequencing."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts/harness_registry.py"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/command_registry.py"
  - "tests/test_harness_registry.py, tests/test_install_skill.py"
  - "README.md, src/cicadas/README.md, release-notes.md, docs/"
index:
  partition_one: "## Partition: feat/harness-registry"
  partition_two: "## Partition: feat/install-resolution"
  partition_three: "## Partition: feat/detect-doctor"
  partition_four: "## Partition: feat/docs-release"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/harness-registry"
---

# Tasks: Multi-harness skill installation

Test command used below: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/` (add `-p "test_NAME.py"` for one file). Lint: `source .venv/bin/activate && ruff check src/ tests/`.

## Partition: feat/harness-registry

- [x] Create `src/cicadas/scripts/harness_registry.py` with the frozen `Harness` dataclass (fields per tech-design Data Models), type hints on every field and function, and imports at the top. Done when `python3 -c "import harness_registry"` succeeds with `PYTHONPATH=src/cicadas/scripts`. (FR-1) <!-- id: 1 -->
- [x] Read the full vendor pages for Claude Code, Codex, Gemini CLI, OpenCode, Cursor and Antigravity; record each user and project directory, `source_url` and `verified` date in the registry; note any disagreement with the technical brief in `decisions.md` of the active initiative. Done when each of the six entries has a URL and date and no entry relies on a search excerpt. (FR-1, FR-2, FR-4) <!-- id: 2 -->
- [x] Add the `agents-shared` entry (`.agents/skills` user and project) and the Rovo Dev entry (user only, experimental until a vendor page confirms it). Done when both entries exist and the Rovo Dev entry has `status` experimental. (FR-2) <!-- id: 3 -->
- [x] Add experimental entries for windsurf, goose, cline, roo-code, kiro, junie, copilot and amp from the third-party lists, promoting any entry to supported only if its vendor page is read and cited. Done when each entry is present with a `status` value and promoted entries carry URL and date. (FR-2) <!-- id: 4 -->
- [x] Add detection hints (`detect_dirs`, `detect_exes`), `reads_user` and `reads_project` aliases, legacy user directories and the Cursor legacy rule file to the relevant entries. Done when the codex entry lists `.codex/skills` as legacy and the cursor entry lists `.cursor/rules/cicadas.mdc`. (FR-1, FR-4, FR-6, FR-7) <!-- id: 5 -->
- [x] Add lookup helpers: find by name or alias, list supported, list all, and resolve an agent selector. Done when helper unit tests cover aliases and unknown names. (FR-1) <!-- id: 6 -->
- [x] Write `tests/test_harness_registry.py`: unique names and aliases, no alias equal to `all` or `detected`, supported entries have non-empty `source_url` and an ISO `verified` date, codex and cursor expectations from the approach. Done when the new test file passes. (FR-1, FR-8) <!-- id: 7 -->
- [x] Reflect: update active specs to match the code, run the full test suite and `ruff check src/ tests/`, and run Code Review on the branch. Done when the suite and lint pass. (FR-1) <!-- id: 8 -->
- [x] Merge feat/harness-registry into initiative/multi-harness-support directly (lifecycle: no feature PRs) after Code Review passes <!-- id: PR-feature-1 -->

## Partition: feat/install-resolution

- [x] Extend `Target` with `agents`, `scope` and `status`, keep `agent` as a property returning the first agent, and extend `Result.to_dict` with `agents`, `scope`, `status`. Done when existing JSON keys are unchanged and a test asserts the new keys. (FR-1, FR-8) <!-- id: 10 -->
- [x] Rewrite `resolve_targets` around the registry with its current signature: names, aliases, `all` (supported only), expansion of HOME, XDG_CONFIG_HOME and cwd, and `UsageError` before any write for unknown names and for `--dest` with more than one directory. Done when the unknown-agent error lists the registry names. (FR-1, FR-2) <!-- id: 11 -->
- [x] Support `--project` for every agent with a project directory: an explicitly named agent without one exits 1 before writing; `all` skips it with an `[INFO]` note. Done when a test installs each supported agent under a temporary project directory. (FR-3) <!-- id: 12 -->
- [x] Implement `group_targets` to merge targets that resolve to the same path, preserving registry order, and route install, update, uninstall and dry-run through the grouped targets. Done when `--agent codex,gemini-cli,agents-shared` writes one directory and lists three agents. (FR-5) <!-- id: 13 -->
- [x] Skip experimental entries in `all`, with an `[INFO]` note, and install them when named explicitly. Done when a test covers both paths. (FR-2) <!-- id: 14 -->
- [x] Install Cursor as a native skill directory (`~/.cursor/skills/cicadas`, `.cursor/skills/cicadas`) and stop writing `.mdc` rules; keep a rule-recognition helper (frontmatter `name: cicadas`) for later partitions. Done when the Cursor test finds `SKILL.md` and `scripts/` and no `.mdc`. (FR-4) <!-- id: 15 -->
- [x] Point Codex at `~/.agents/skills` and Antigravity at its verified documented paths, with the old locations kept only as legacy data in the registry. Done when install tests assert the new paths. (FR-4) <!-- id: 16 -->
- [x] Compute `tree_hash` once per run and reuse it for stamps and comparisons. Done when a test counts one hash computation per run through a counting wrapper on a pure function. (FR-8) <!-- id: 17 -->
- [x] Update `command_registry.py` help text for install-skill. Done when `cicadas install-skill --help` mentions `all` and `detected`. (FR-8) <!-- id: 18 -->
- [x] Update `tests/test_install_skill.py` for corrected paths only (each updated assertion gets a comment naming the reason) and add tests for every supported agent at user and project scope, dedupe under `all`, experimental skipping, and a previous-version stamp being recognized. Done when the full suite passes. (FR-2, FR-3, FR-5, FR-8) <!-- id: 19 -->
- [x] Reflect: update active specs, run the full suite and lint, and run Code Review on the branch. Done when both pass. (FR-1) <!-- id: 20 -->
- [x] Merge feat/install-resolution into initiative/multi-harness-support directly (lifecycle: no feature PRs) after Code Review passes <!-- id: PR-feature-2 -->

## Partition: feat/detect-doctor

- [x] Implement `detect_harnesses(env)` (directories under HOME and executables on the env PATH) and wire `--detect`, mutual exclusion with `--agent`, and the `detected` selector. Done when the stub-executable test reports exactly the two seeded harnesses. (FR-6) <!-- id: 30 -->
- [x] Implement `diagnose` and a `Finding` record with states current, outdated, absent, shadowed, legacy and foreign, plus a fix command for each fixable state. Done when each state has a test. (FR-7) <!-- id: 31 -->
- [x] Implement shadow detection using `reads_user` and `reads_project`, comparing stamp versions, and reporting both paths. Done when a project install with a different version than a user install is reported `shadowed`. (FR-7) <!-- id: 32 -->
- [x] Add `--doctor`, `--strict` and the exit-code rule (0 by default, 2 only with `--strict` and a finding), with `--json` output carrying `findings`. Done when exit-code tests pass for clean and problem states. (FR-7) <!-- id: 33 -->
- [x] Add `--uninstall --legacy` removing only Cicadas-owned legacy paths (stamped directory, symlink to the source, rule file with `name: cicadas` frontmatter) and skipping foreign files; reject `--legacy` without `--uninstall`. Done when ownership tests cover owned and foreign cases. (FR-4, FR-7) <!-- id: 34 -->
- [x] Verify read-only behavior: a test hashes a temporary HOME before and after `--detect` and `--doctor` and asserts equality. Done when the test passes. (FR-6, FR-7) <!-- id: 35 -->
- [x] Reflect: update active specs, run the full suite and lint, and run Code Review on the branch. Done when both pass. (FR-8) <!-- id: 36 -->
- [x] Merge feat/detect-doctor into initiative/multi-harness-support directly (lifecycle: no feature PRs) after Code Review passes <!-- id: PR-feature-3 -->

## Partition: feat/docs-release

- [x] Add the supported-harness table to `README.md` (agent, user path, project path, status, verified date) and mirror it in `src/cicadas/README.md` and any HOW-TO under `docs/`. Done when every supported registry name appears in the README table. (FR-9) <!-- id: 40 -->
- [x] Document `--agent all`, `detected`, `--project`, `--detect`, `--doctor`, `--strict`, `--uninstall --legacy`, the shared-directory behavior and the project-trust note. Done when each flag appears in the README usage section. (FR-9) <!-- id: 41 -->
- [x] Add a test comparing the set of supported registry names to the names in the README table. Done when the test passes and fails if one side drifts. (FR-9) <!-- id: 42 -->
- [x] Write the release-notes entry naming the corrected Codex, Cursor and Antigravity paths and the doctor-based migration steps. Done when the entry exists and the commands in it run against a temporary HOME. (FR-9, FR-4) <!-- id: 43 -->
- [x] Run the update-docs skill, then the full suite and `ruff check src/ tests/`, and run Code Review on the branch. Done when all pass. (FR-9) <!-- id: 44 -->
- [x] Merge feat/docs-release into initiative/multi-harness-support directly (lifecycle: no feature PRs) after Code Review passes <!-- id: PR-feature-4 -->

## Initiative Boundary

- [ ] Manual verification on the maintainer's machine: install for Claude Code, Codex, Gemini CLI, Cursor and Antigravity, start each agent, and confirm the skill appears in its catalog; record results in the initiative notes. (FR-2, FR-4) *(Scripted checks passed in a temporary HOME on 2026-12-25; starting each real agent is still open.)* <!-- id: 98 -->
- [x] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/multi-harness-support → master and await merge approval before continuing <!-- id: 100 -->
