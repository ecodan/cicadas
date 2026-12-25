---
summary: "Add a typed harness registry module (harness_registry.py) that install_skill.py consumes: each entry carries user and project skill directories, aliases, detection hints, legacy locations, status (supported or experimental), vendor source URL and verification date. Targets are grouped by resolved directory so a shared path such as .agents/skills is written once for all agents that read it. Cursor moves to native skill folders and Codex to ~/.agents/skills, with legacy installs reported by a new --doctor mode and removed only by an explicit command. Adds --detect, agent selectors all and detected, and project scope for every agent. Stdlib only, no new dependencies, stamp format unchanged."
phase: "tech"
when_to_load:
  - "When implementing or reviewing the harness registry, target resolution and grouping, install, doctor, detect, or legacy migration code."
  - "When checking that a change still conforms to the agreed registry-driven, deduplicated installer design."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/harness_registry.py (new)"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/command_registry.py"
  - "tests/test_install_skill.py, tests/test_harness_registry.py (new)"
index:
  overview: "## Overview & Context"
  stack: "## Tech Stack & Dependencies"
  structure: "## Project / Module Structure"
  adrs: "## Architecture Decisions (ADRs)"
  data_models: "## Data Models"
  interfaces: "## API & Interface Design"
  conventions: "## Implementation Patterns & Conventions"
  security_performance: "## Security & Performance"
  implementation_sequence: "## Implementation Sequence"
next_section: "Implementation Sequence"
---

# Tech Design: Multi-harness skill installation

## Progress

- [x] Overview & Context
- [x] Tech Stack & Dependencies
- [x] Project / Module Structure
- [x] Architecture Decisions (ADRs)
- [x] Data Models
- [x] API & Interface Design
- [x] Implementation Patterns & Conventions
- [x] Security & Performance
- [x] Implementation Sequence

---

## Overview & Context

**Summary:** Target knowledge moves out of `resolve_targets` into a registry of frozen dataclass entries in a new module, `harness_registry.py`. `install_skill.py` resolves the operator's selection (names, `all`, `detected`) against the registry for a scope (user or project), groups the resulting targets by resolved directory, and runs the existing stage-and-replace install once per directory. Two new read-only modes, `--detect` and `--doctor`, reuse the same registry. A typed Python module was chosen over a data file so that types, completeness checks and the vendor-source requirement are enforced by tests and the type checker, and so the registry ships with the package without extra packaging rules.

### Cross-Cutting Concerns

1. **Ownership safety** — Cicadas only modifies or removes paths it created: a directory carrying the `.cicadas-install.json` stamp, a symlink to the source tree, or a legacy rule recognized by the rule below. Everything else is `foreign` and left alone unless `--force` applies to an install target.
2. **Read-only modes stay read-only** — `--detect` and `--doctor` never create, modify or remove anything, including parent directories.
3. **Testability** — every function that touches the environment takes `env` (HOME, PATH, XDG_CONFIG_HOME, CODEX_HOME) and `cwd` as parameters, so tests run against temporary directories with no mocks.
4. **Backward compatibility** — flags, exit codes, the stamp file format and existing JSON keys are unchanged; new JSON keys are additive.

### Brownfield Notes

- Touches only the install path: `install_skill.py` helpers `tree_hash`, `read_stamp`, `stage_and_replace`, `install_dir`, `uninstall`, `remove_path` and `points_at_source` keep their behavior and are reused.
- `command_registry.py` keeps one `install-skill` entry, with updated help text only.
- The skill content, `.cicadas/` state and every other CLI command are unchanged.
- `Target.agent` and `Result.agent` stay as the first agent name so older consumers of the JSON keep working.

---

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python 3.10+ stdlib | Same as the rest of `scripts/`; the installer must run with no installed dependencies |
| **Framework** | None (argparse, as today) | Existing CLI pattern |
| **Database** | None | Registry is code; install state is the existing stamp file |
| **Testing** | unittest-style tests run under pytest, real temp directories | Project convention: real filesystems over mocks |
| **Key Libraries** | `dataclasses`, `pathlib`, `shutil.which`, `hashlib` | All stdlib and already in use |

**New dependencies introduced:**
- None.

**Dependencies explicitly rejected:**
- `pyyaml` or `tomllib` for a registry data file: unnecessary when the registry is a typed Python module, and adds a parse and validation layer.
- A shelled-out `npx skills` or similar third-party skill installer: network access at install time, outside the control of this project, and the paths they write conflict between tools.

---

## Project / Module Structure

```
src/cicadas/scripts/
├── harness_registry.py        # [NEW] Harness dataclass, REGISTRY tuple, lookup and selection helpers
├── install_skill.py           # [MODIFIED] resolve, group, install, detect, doctor, legacy handling
└── command_registry.py        # [MODIFIED] help text for install-skill
tests/
├── test_harness_registry.py   # [NEW] registry completeness and consistency tests
└── test_install_skill.py      # [MODIFIED] per-target, scope, dedupe, detect, doctor, legacy tests
README.md, src/cicadas/README.md, release-notes.md, docs/   # [MODIFIED] supported-harness table and migration notes
```

**Key structural decisions:**
- The registry module has no I/O and imports nothing from `install_skill.py`; the installer imports it. This keeps the data testable on its own.
- Path expansion (HOME, XDG_CONFIG_HOME, CODEX_HOME, cwd) happens only in `install_skill.py`, never in registry data.
- One new module, not a package, matching the flat `scripts/` layout and its flat imports.

---

## Architecture Decisions (ADRs)

### ADR-1: Registry is a typed Python module

**Decision:** Harness knowledge lives in `harness_registry.py` as a tuple of frozen `Harness` dataclasses.

**Rationale:** Types, required fields and the rule that every supported entry has a source URL and verification date are checked by tests with no parser. A JSON or TOML file would add a loader, a schema, and package-data handling for a few dozen rows. Rejected alternatives: a JSON data file (needs schema validation and package-data inclusion), per-harness plugin modules (over-engineered for static data).

**Affects:** `harness_registry.py`, `install_skill.py`, `tests/test_harness_registry.py`.

### ADR-2: Group targets by resolved directory, and prefer the shared path where a harness documents it

**Decision:** After resolving the selection, targets with the same resolved path are merged into one install that lists every agent served. A harness resolves to the shared `.agents/skills` path when its vendor documentation lists that path as primary or as an equal-precedence alias (Codex, Gemini CLI, Antigravity project scope, the generic target); it resolves to its own folder when the shared path is only a compatibility fallback (OpenCode, Cursor, Claude Code).

**Rationale:** Writing one copy per agent into folders that several harnesses read yields name collisions and shadowing. Rejected alternatives: one copy per agent regardless (collisions), and symlinking harness folders to a single copy (fragile on Windows and breaks when the target is removed).

**Affects:** `resolve_targets`, result grouping, `Harness.user_dir` and `project_dir` values.

### ADR-3: Cursor installs as a native skill directory

**Decision:** Cursor installs the full skill directory to `~/.cursor/skills/cicadas` or `.cursor/skills/cicadas`. The `.mdc` rule install is removed. A previously installed Cicadas rule is detected as legacy.

**Rationale:** Cursor documents native skills, which carry `scripts/` and `templates/`, so relative references resolve. The old verbatim `.mdc` copy has invalid rule frontmatter and no scripts. Rejected alternative: keep generating a rule file with valid frontmatter plus a separate scripts copy, which doubles the surface to maintain for no benefit.

**Affects:** `install_skill.py` (`install_rule` removed from the install path, kept for legacy detection and removal), registry entry for `cursor`.

### ADR-4: Experimental status gates `all` and `detected`

**Decision:** Each entry is `supported` (vendor-documented) or `experimental`. `all` and `detected` only select supported entries; experimental entries install only when named explicitly, with an `[INFO]` note.

**Rationale:** A wrong path silently installs a skill the harness never reads. Third-party lists conflict for several harnesses, so only vendor-confirmed paths join the default set. Rejected alternative: include everything and rely on doctor; it hides the uncertainty from the operator.

**Affects:** `Harness.status`, selection helpers, README table.

### ADR-5: Detect and doctor are flags on install-skill

**Decision:** `--detect` and `--doctor [--strict]` are modes of `install_skill.py`, not new top-level subcommands.

**Rationale:** They share registry resolution, path expansion and ownership logic with install. Separate scripts would duplicate it and grow `command_registry.py`. Rejected alternative: a `doctor` subcommand, which would also invite confusion with repo-state checks like `cicadas check`.

**Affects:** `build_parser`, `run`, `main`.

### ADR-6: Migration off legacy locations is explicit

**Decision:** Legacy installs (`~/.codex/skills/cicadas`, `~/.gemini/antigravity/skills/cicadas`, `.cursor/rules/cicadas.mdc`) are reported by doctor and removed only with `--uninstall --legacy` for the named agents. `--update` never touches them.

**Rationale:** Deleting a path during an update surprises users who still run an older harness version that reads it. Rejected alternative: automatic move during `--update`.

**Affects:** `doctor`, `uninstall`, `Harness.legacy_user_dirs`, `Harness.legacy_rule_files`.

### ADR-7: Doctor exit code is opt-in

**Decision:** Doctor exits 0 unless `--strict` is passed and a problem is found, in which case it exits 2.

**Rationale:** Operators run doctor interactively far more often than in CI, and existing consumers treat any non-zero exit as failure. Rejected alternative: non-zero by default, which would break scripts that run doctor informationally.

**Affects:** `run`, `main`.

---

## Data Models

### New Models

```python
@dataclass(frozen=True)
class Harness:
    name: str                              # canonical --agent value, for example "gemini-cli"
    label: str                             # display name
    status: str                            # "supported" or "experimental"
    user_dir: str | None                   # relative to HOME (or XDG_CONFIG_HOME when user_base is "xdg")
    project_dir: str | None                # relative to the project root, None when the harness has no project folder
    source_url: str                        # vendor documentation page
    verified: str                          # ISO date the path was checked against source_url
    user_base: str = "home"                # "home" or "xdg"
    aliases: tuple[str, ...] = ()          # extra accepted --agent names
    reads_user: tuple[str, ...] = ()       # other user dirs this harness scans (for shadow detection)
    reads_project: tuple[str, ...] = ()    # other project dirs this harness scans
    detect_dirs: tuple[str, ...] = ()      # paths under HOME whose presence suggests the harness is installed
    detect_exes: tuple[str, ...] = ()      # executable names looked up on PATH
    legacy_user_dirs: tuple[str, ...] = () # previous skill folders written by older Cicadas versions
    legacy_rule_files: tuple[str, ...] = ()# previous project-relative rule files, such as .cursor/rules/cicadas.mdc
```

```python
@dataclass(frozen=True)
class Target:
    agents: tuple[str, ...]   # every selected agent served by this directory
    path: Path                # resolved install directory (.../cicadas)
    scope: str                # "user" or "project"
    status: str               # "supported" or "experimental" (experimental if any served agent is)
    @property
    def agent(self) -> str    # first agent, kept for compatibility
```

**Key field decisions:**
- `user_dir` and `project_dir` are plain relative strings, not `Path`, so the registry stays I/O-free and trivially comparable in tests.
- `verified` is a string date, not a `date`, to keep the registry import cheap and the README generation trivial.
- `Target.kind` is removed: every install is now a skill directory. Legacy rule handling is a separate code path.

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| `Result` | Adds `agents`, `scope`, `status`; `agent` keeps the first agent | No; additive JSON keys |
| Install stamp `.cicadas-install.json` | Unchanged (`version`, `source`, `mode`, `tree_hash`, `installed_at`) | No |
| `ALL_AGENTS`, `USER_AGENTS` constants | Derived from the registry (supported names), kept as module attributes | No for importers; values grow |
| Codex install location | `~/.codex/skills/cicadas` becomes legacy; `~/.agents/skills/cicadas` is current | Yes, explicit via doctor and `--uninstall --legacy` |
| Cursor install | Rule file becomes skill directory | Yes, explicit |
| Antigravity install | `~/.agents/skills` (user) becomes the documented Antigravity path or the shared path as verified | Yes, explicit if the path changes |

### Schema / Migration Notes

- No stored data changes. Migration is file relocation only and is operator-triggered.
- Rollback of the whole initiative is a revert of the release; installs written by the new version stay valid skill directories that the older installer recognizes through the unchanged stamp.
- Legacy rule ownership: a `cicadas.mdc` file is Cicadas-created when its frontmatter contains `name: cicadas`, because the old installer wrote the skill file verbatim. Any other file at that path is `foreign`.

---

## API & Interface Design

### New Endpoints / Commands

```
cicadas install-skill --agent NAMES [--project] [--link] [--update] [--force] [--dest DIR] [--dry-run] [--uninstall [--legacy]] [--json]
    NAMES: comma-separated registry names or aliases, or all, or detected
    Output: one result per physical directory; exit 0 ok, 1 usage error or failed write
    Errors: unknown agent; --project for an agent without a project folder (explicit name only);
            --dest with more than one resulting directory; --legacy without --uninstall

cicadas install-skill --detect [--json]
    Read-only. Output: one line per detected supported or experimental harness with the evidence (directory or executable).
    Exit 0 always. Mutually exclusive with --agent.

cicadas install-skill --doctor [--agent NAMES] [--project] [--strict] [--json]
    Read-only. Default selection when --agent is omitted: all supported harnesses.
    Output: one line per target with state in current, outdated, absent, shadowed, legacy, foreign, and a fix command when applicable.
    Exit 0; exit 2 only with --strict and at least one outdated, shadowed, legacy or foreign finding.
```

JSON shape (additive): the top-level object keeps `ok`, `version`, `notes`, `results`, `error`. Each result keeps `agent`, `path`, `action`, `reason` and adds `agents`, `scope`, `status`. Detect adds `detected` (list of name, evidence). Doctor adds `findings` (list of agents, path, state, detail, fix).

### Interface Contracts

```python
def resolve_targets(agents: list[str], env: Mapping[str, str], dest: Path | None, project: bool, cwd: Path) -> tuple[list[Target], list[str]]: ...
def group_targets(raw: list[tuple[str, Path, str, str]]) -> list[Target]: ...      # merge by resolved path, keep registry order
def detect_harnesses(env: Mapping[str, str]) -> list[tuple[str, str]]: ...         # (name, evidence); read-only
def diagnose(targets: list[Target], env: Mapping[str, str], cwd: Path) -> list[Finding]: ...  # read-only
```

`resolve_targets` keeps its current signature, so existing callers and tests keep working. It raises `UsageError` before any write.

### Backward Compatibility

- Names `claude-code`, `codex`, `antigravity`, `rovodev`, `cursor` remain valid. `rovodev` stays user-scope only until a project path is verified.
- `--agent cursor --project` still works and now writes `.cursor/skills/cicadas`; `--agent cursor` without `--project` is now valid (previously an error).
- Operators with existing Codex, Antigravity or Cursor installs keep them working; doctor reports them as legacy and prints the migration command.
- `CODEX_HOME` is honored only for the legacy Codex location, since the documented Codex user path is `~/.agents/skills`.

---

## Implementation Patterns & Conventions

### Naming Conventions

| Construct | Convention | Example |
|-----------|-----------|---------|
| Functions | snake_case with a verb | `group_targets()`, `detect_harnesses()` |
| Classes | PascalCase | `Harness`, `Target`, `Finding` |
| Constants | UPPER_SNAKE | `REGISTRY`, `SKILL_FOLDER` |
| Agent names | lowercase kebab-case | `gemini-cli`, `agents-shared` |
| Tests | `test_` plus behavior | `test_all_installs_each_directory_once` |

### Error Handling Pattern

```python
try:
    targets, notes = resolve_targets(agents, env, args.dest, args.project, cwd)
except UsageError as e:
    return 1, ok_false(str(e))
```

**Rules:**
- Validation errors raise `UsageError` before any filesystem write.
- Per-target `OSError` becomes a `failed` result and sets exit 1, without aborting remaining targets (current behavior).
- Read-only modes catch `OSError` per path and report it as a finding detail rather than failing the run.
- Every error message names the flag or command that fixes it.

### Testing Pattern

```python
class InstallSkillTest(CicadasTest):
    def test_all_installs_each_directory_once(self) -> None:
        home = self.make_home()
        code, out = install_skill.run(["--agent", "all", "--json"], env=self.env(home), cwd=self.tmp)
        paths = [r["path"] for r in out["results"]]
        self.assertEqual(len(paths), len(set(paths)))
```

**Coverage expectations:** all new functions covered, including each registry entry installing at user and project scope; 100% on ownership checks used before removal.
**Mocking strategy:** none for filesystem or git; stub executables are real files on a temporary PATH. Pure registry-consistency checks need no fixtures.

---

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Deleting user data during uninstall or legacy removal | Remove only stamped directories, symlinks to the source, or rule files with `name: cicadas` frontmatter; otherwise report `foreign` and skip |
| Writes outside intended folders | All targets are built from registry-relative paths joined to HOME, XDG_CONFIG_HOME or cwd; `--dest` is the only override and requires exactly one resulting directory |
| Untrusted project skills | Project installs print a reminder that some harnesses gate project skills on trust; Cicadas does not change harness trust settings |
| Detection leaking information | Detection only checks existence of listed paths and executables; nothing is read or transmitted |
| Symlink races on stage-and-replace | Existing temp-sibling-then-rename flow is reused; targets are resolved before writing |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| Tree hash cost per target | One hash per run | Compute `tree_hash(SOURCE_DIR)` once and pass it to stamps and comparisons instead of recomputing per target |
| Number of targets | Under 20 directories | Linear; no optimization needed |

### Observability

- **Logs:** No log file. Operator-visible lines as specified in the Operator Experience; `--json` carries the full structure.
- **Metrics:** None.
- **Traces:** None.

---

## Implementation Sequence

1. **Registry and its tests** *(blocking)* — `harness_registry.py` with entries, status and sources, and `test_harness_registry.py` (unique names and aliases, supported entries have source and date, no two supported entries share a name with another's alias).
2. **Path verification pass** *(blocking for supported status)* — Check each entry against its vendor page and record the URL and date; downgrade to experimental anything that cannot be confirmed. Claude Code, Codex, Gemini CLI, OpenCode, Cursor and Antigravity first.
3. **Resolution and grouping** *(depends on 1)* — Rewrite `resolve_targets` around the registry; add `group_targets`; project scope for all agents; `all` selection (the `detected` selector arrives with step 5).
4. **Install, update and uninstall on grouped targets** *(depends on 3)* — Reuse `install_dir`; hash once; Cursor skill directory; legacy rule recognition.
5. **Detect and doctor** *(depends on 4)* — Read-only modes, the `detected` selector, shadow detection, legacy findings, `--strict`.
6. **Tests per target and mode** *(parallel with 3 to 5)* — Per-agent user and project installs, dedupe, experimental skipping, detect with stub executables, doctor states, legacy removal ownership, backward-compatible stamps and JSON keys.
7. **Docs and release notes** *(depends on 2 to 5)* — Supported-harness table checked against the registry by a test; migration notes for Codex, Cursor and Antigravity.

**Parallel work opportunities:** The vendor verification in step 2 can run alongside step 1, and tests (step 6) can be written alongside each step. Steps 3 to 5 all edit `install_skill.py`, so the approach serializes them as separate partitions.

**Known implementation risks:**
- Antigravity documents more than one global path across product versions; confirm against the current official page before marking it supported, and keep the other as legacy or secondary.
- Cursor and Rovo Dev details were confirmed only from search excerpts or not at all; re-verify against the full vendor pages before shipping.
- `~/.agents/skills` is shared by several harnesses, so a doctor shadow report must distinguish "another Cicadas copy" from "another skill with the same name".
