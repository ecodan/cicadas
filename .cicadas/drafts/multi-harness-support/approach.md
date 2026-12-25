---
summary: "Four sequential partitions: (1) harness-registry, the typed registry plus vendor path verification and its consistency tests; (2) install-resolution, registry-driven resolution, project scope for all agents, grouped installs, native Cursor and Codex paths; (3) detect-doctor, read-only detect and doctor modes plus explicit legacy removal; (4) docs-release, the supported-harness table, a registry-versus-README test and migration notes. Partitions 2 and 3 edit the same file (install_skill.py), so they run in sequence rather than in parallel."
phase: "approach"
when_to_load:
  - "When starting registered feature branches or reviewing partition scope, sequencing, and dependencies for the multi-harness installer."
  - "When deciding what can proceed in parallel and what must wait."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts/harness_registry.py"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/command_registry.py"
  - "tests/"
  - "README.md, src/cicadas/README.md, release-notes.md, docs/"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Alternatives Considered"
---

# Approach: Multi-harness skill installation

## Strategy

Build from data outward. First the registry, because every later piece reads it and because vendor verification decides which harnesses ship as supported. Then the install path (resolution, grouping, project scope, Cursor and Codex corrections), which is the user-visible value and must stay backward compatible. Then the read-only modes (detect, doctor) and legacy removal, which depend on resolved and grouped targets. Last, documentation and release notes, which depend on the final flag set and the final supported list. Partitions are sequential: three of the four modify `install_skill.py` or consume its final behavior, and a single-file merge conflict costs more than the parallelism would save. Each partition leaves the installer working and the existing tests passing.

## Partitions (Feature Branches)

### Partition 1: Harness registry → `feat/harness-registry`
**Modules**: `src/cicadas/scripts/harness_registry.py`, `tests/test_harness_registry.py`
**Scope**: Create the `Harness` dataclass and the `REGISTRY` tuple with entries for claude-code, codex, gemini-cli, opencode, antigravity, cursor, rovodev, agents-shared and the experimental harnesses (windsurf, goose, cline, roo-code, kiro, junie, copilot, amp). Verify each path against its vendor page, record `source_url` and `verified`, and downgrade unconfirmed entries to experimental. Add lookup helpers (by name or alias, supported subset). Nothing imports the registry yet.
**Dependencies**: None

#### Artifact Type
library

#### How to Run
- start: not applicable (library module with unit tests)
- teardown: not applicable

#### Acceptance Criteria
- [ ] `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests -p "test_harness_registry.py"` exits 0.
- [ ] A test fails for any `supported` entry with an empty `source_url` or a `verified` value that is not an ISO date.
- [ ] A test fails when two entries share a name or alias, or when an alias collides with `all` or `detected`.
- [ ] A test asserts the codex entry resolves its user directory to `.agents/skills` and keeps `.codex/skills` as a legacy directory.
- [ ] A test asserts the cursor entry has `.cursor/skills` as user and project directories and lists `.cursor/rules/cicadas.mdc` as a legacy rule file.
- [ ] The existing full test suite still passes (`python3 -m unittest discover -s tests/` with `PYTHONPATH=src/cicadas/scripts:tests`).
- [ ] Each supported entry's `source_url` was read in full on its vendor page on the recorded date. <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. Write the `Harness` dataclass and helper functions with type hints.
2. Verify Claude Code, Codex, Gemini CLI, OpenCode, Cursor and Antigravity against vendor pages; record URLs and dates; read the full Cursor and Antigravity pages rather than search excerpts.
3. Add remaining harnesses as experimental unless the vendor page confirms them.
4. Write the registry consistency tests.

### Partition 2: Install resolution and grouping → `feat/install-resolution`
**Modules**: `src/cicadas/scripts/install_skill.py`, `src/cicadas/scripts/command_registry.py`, `tests/test_install_skill.py`
**Scope**: Rewrite `resolve_targets` around the registry; add `group_targets`; support `all` and `detected` selectors (with `detected` backed by a minimal read-only detection helper shared later with `--detect`); project scope for every agent with a project directory; Cursor as a native skill directory; Codex at the documented path; `Target` and `Result` gain `agents`, `scope`, `status`; compute the tree hash once per run; update `command_registry.py` help text. Keep flags, exit codes and stamp format compatible.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py install-skill --agent all --dry-run --json` (with HOME pointed at a temporary directory)
- teardown: none; the command is not a persistent process

#### Acceptance Criteria
- [ ] With a temporary HOME, `install-skill --agent NAME` for each supported agent exits 0 and creates `SKILL.md` under that agent's registry user path.
- [ ] With `--project` in a temporary directory, each agent with a project path installs under it; an explicitly named agent without one exits 1 before writing anything.
- [ ] `--agent all --json` lists no two results with the same `path`, and each result's `agents` includes every agent that resolves to it.
- [ ] `--agent codex,gemini-cli,agents-shared` writes exactly one directory, `~/.agents/skills/cicadas`.
- [ ] `--agent cursor` creates `.cursor/skills/cicadas/SKILL.md` and `scripts/`, and no `.mdc` file.
- [ ] Experimental agents are skipped by `all` with an `[INFO]` note and install when named explicitly.
- [ ] Existing `tests/test_install_skill.py` cases pass, except cases that assert a path deliberately corrected here, each updated with the reason.
- [ ] A stamp written by the previous version is still recognized as Cicadas-owned by update and uninstall.

#### Implementation Steps
1. Add `Target.agents`, `scope`, `status` and keep `agent` as a property.
2. Implement selection (names, aliases, `all`, `detected`) and path expansion with env and cwd parameters.
3. Implement `group_targets` and route install, update, uninstall and dry-run through grouped targets.
4. Remove the cursor-rule install path from install (keep a rule-recognition helper for Partition 3).
5. Hash the source tree once per run.
6. Add per-agent, scope, dedupe and compatibility tests.

### Partition 3: Detect, doctor and legacy removal → `feat/detect-doctor`
**Modules**: `src/cicadas/scripts/install_skill.py`, `tests/test_install_skill.py`
**Scope**: Add `--detect`, `--doctor [--strict]`, and `--uninstall --legacy`. Doctor classifies each target as current, outdated, absent, shadowed, legacy or foreign, prints a fix command, and supports `--json`. Detection never writes. Legacy removal deletes only Cicadas-owned legacy paths (stamped directory, symlink to the source, or rule file with `name: cicadas` frontmatter).
**Dependencies**: Requires Partition 2

#### Artifact Type
cli

#### How to Run
- start: `python src/cicadas/scripts/cicadas.py install-skill --doctor --json` (with HOME pointed at a temporary directory)
- teardown: none

#### Acceptance Criteria
- [ ] With a temporary HOME containing only `.gemini`, and a PATH containing only a stub `opencode` executable, `--detect --json` reports exactly those two harnesses and the evidence for each.
- [ ] `--detect` and `--doctor` leave a temporary HOME byte-for-byte unchanged (tree hash before equals after).
- [ ] Doctor reports `current` for a fresh install, `outdated` after a stamp version change, `absent` when nothing is installed, and `legacy` for `~/.codex/skills/cicadas` and a Cicadas-created `cicadas.mdc`.
- [ ] A project install with a different stamp version than a user install of the same agent is reported `shadowed` with both paths.
- [ ] `--doctor` exits 0 with problems present; `--doctor --strict` exits 2 in the same situation and 0 when everything is current.
- [ ] `--uninstall --legacy --agent codex,cursor` removes only Cicadas-owned legacy paths and reports a `foreign` file at the same path as skipped.
- [ ] `--agent detected` with nothing detected exits 0, writes nothing, and prints the no-harness note.

#### Implementation Steps
1. Implement `detect_harnesses` (directories under HOME, executables on the env PATH) and wire `--detect` and `detected`.
2. Implement `diagnose` and the `Finding` record, including shadow detection through each harness's `reads_user` and `reads_project`.
3. Add `--doctor`, `--strict`, `--legacy` and the exit-code rules.
4. Add read-only and ownership tests, including the foreign-file cases.

### Partition 4: Docs and release → `feat/docs-release`
**Modules**: `README.md`, `src/cicadas/README.md`, `release-notes.md`, `docs/`, `tests/test_install_skill.py`
**Scope**: Document the supported-harness table (agent, user path, project path, status, verified date), the new flags and selectors, and the migration notes for Codex, Cursor and Antigravity. Add a test that every supported registry name appears in the README table and vice versa. Use the update-docs skill before the final commit.
**Dependencies**: Requires Partition 3

#### Artifact Type
library

#### How to Run
- start: not applicable (documentation and a unit test)
- teardown: not applicable

#### Acceptance Criteria
- [ ] `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/` exits 0, including a test that the set of supported registry names equals the set of names in the README harness table.
- [ ] `release-notes.md` has an entry naming the corrected Codex, Cursor and Antigravity paths and the `--doctor` migration steps.
- [ ] `ruff check src/ tests/` exits 0.
- [ ] README text is readable and the table renders correctly. <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. Generate or hand-write the README table from the registry and add the equality test.
2. Document flags, selectors, shared-directory behavior and the project-trust note.
3. Write the release-notes entry with migration commands.
4. Run lint and the full suite.

## Sequencing

Partitions run strictly in order. Partition 1 has no code dependents until Partition 2 imports it. Partitions 2 and 3 both modify `install_skill.py` and its test file, so they are serialized to avoid merge conflicts; Partition 3 needs the grouped `Target` model from Partition 2. Partition 4 needs the final flags and supported list.

```mermaid
graph LR
    P1[Partition 1: registry] --> P2[Partition 2: resolution]
    P2 --> P3[Partition 3: detect and doctor]
    P3 --> P4[Partition 4: docs and release]
```

### Partitions DAG

```yaml partitions
- name: feat/harness-registry
  modules: [src/cicadas/scripts/harness_registry.py, tests/test_harness_registry.py]
  depends_on: []

- name: feat/install-resolution
  modules: [src/cicadas/scripts/install_skill.py, src/cicadas/scripts/command_registry.py, tests/test_install_skill.py]
  depends_on: [feat/harness-registry]

- name: feat/detect-doctor
  modules: [src/cicadas/scripts/install_skill.py, tests/test_install_skill.py]
  depends_on: [feat/install-resolution]

- name: feat/docs-release
  modules: [README.md, src/cicadas/README.md, release-notes.md, docs, tests/test_install_skill.py]
  depends_on: [feat/detect-doctor]
```

## Migrations & Compat

- No stored data changes. The install stamp format is unchanged, so installs made by the previous version are recognized and can be updated or removed by the new version.
- Existing installs at `~/.codex/skills/cicadas`, the previous Antigravity location, and `.cursor/rules/cicadas.mdc` keep working in their harnesses as long as those harnesses still read them. They are reported as legacy and removed only by an explicit `--uninstall --legacy`.
- Existing flags and exit codes are unchanged. `--agent cursor` without `--project` changes from an error to a valid user install.
- Rollback is a revert of the release; new installs remain valid skill directories under the old installer.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| A vendor path is wrong or has moved | Cite source and date per entry, read full vendor pages in Partition 1, keep unconfirmed entries experimental, and let doctor surface mismatches |
| Partition 2 and 3 conflict in `install_skill.py` | Serialize them in the DAG and keep Partition 2's helper signatures stable before Partition 3 starts |
| Existing tests assert paths this initiative corrects | Update only those cases and record the reason in the commit; run the full suite at each partition end |
| Shared-directory grouping hides which harness was selected | Results carry the full `agents` list in text and JSON output |
| Docs drift from the registry | A test compares README table names to the registry |
| Verification relies on third-party sources for some harnesses | Only vendor-confirmed entries are supported; the rest are experimental and excluded from `all` |

## Alternatives Considered

- **Parallel partitions for registry, install and doctor:** rejected because install and doctor edit the same file and share the new `Target` model; the merge cost exceeds the time saved.
- **One single-branch tweak:** rejected because the change spans a new module, behavior changes for three existing agents, two new modes, and documentation, exceeding the tweak threshold and carrying a migration.
- **Per-harness plugin modules or a JSON registry file:** rejected in the tech design (ADR-1); static typed data is simpler to verify.
- **Auto-migrating legacy installs during `--update`:** rejected (ADR-6) because users may still run harness versions that read the old paths.
