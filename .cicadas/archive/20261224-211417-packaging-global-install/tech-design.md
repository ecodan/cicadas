---
summary: "Ship `src/cicadas/` unchanged as an importable data-carrying package named `cicadas` built with hatchling. A thin `cicadas/_cli.py` puts the sibling `scripts/` directory on sys.path and calls the existing `cicadas.py:main`, so the flat script modules and their SKILL_DIR, RUBRICS_DIR and subprocess-by-path logic keep working unchanged in site-packages. A new `scripts/install_skill.py` registered in command_registry copies or symlinks the package directory into per-agent skill folders with a stamp file for ownership. Version comes from importlib.metadata with a pyproject fallback."
phase: "tech"
when_to_load:
  - "When implementing or reviewing packaging, the console entry point, install-skill, or version handling."
  - "When checking changes conform to the agreed technical approach."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "pyproject.toml"
  - "src/cicadas/_cli.py"
  - "src/cicadas/__init__.py"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/cicadas.py"
  - "src/cicadas/scripts/command_registry.py"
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

# Tech Design: packaging-global-install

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

**Summary:** The skill directory `src/cicadas/` already is the unit users install. The design packages that directory as-is into the wheel as the Python package `cicadas`, adds an entry shim that makes the flat script modules importable, and adds an `install-skill` command that treats the installed package directory as the source of the skill to copy or link. This avoids reorganizing script imports (a stated non-goal) and keeps `python src/cicadas/scripts/cicadas.py` working from a checkout.

### Cross-Cutting Concerns

1. **Skill-relative paths** — `headless_common.SKILL_DIR`, `rubric.RUBRICS_DIR` and `synthesize` resolve files relative to `__file__`; the wheel must preserve the `scripts/`, `rubrics/`, `templates/` sibling layout.
2. **Subprocess dispatch** — `command_registry` launches scripts by path under `SCRIPTS_DIR` using the current interpreter; this works from site-packages if the scripts directory ships as files.
3. **Ownership of installs** — every copy install writes a stamp so update and uninstall never touch foreign content.
4. **Checkout parity** — no change may break direct script execution or the existing test suite.

### Brownfield Notes

Touches packaging metadata, one new script, one registry entry and one flag in `cicadas.py`. Must NOT change any existing command behavior, script import style, `install.sh`, or the contents of canon. `utils.get_project_root()` already finds the project by walking up from the working directory, so it works from an installed command.

---

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python 3.11+ (unchanged) | Matches `requires-python` |
| **Build backend** | hatchling | PEP 517, pure Python, explicit include/exclude control for non-Python files, works with pip, pipx and uv |
| **Installer UX** | pipx or uv tool | Isolated tool installs that expose console scripts |
| **Testing** | unittest style, run with pytest | Existing convention; real temp dirs |
| **Key Libraries** | stdlib only for install-skill (`shutil`, `pathlib`, `json`, `importlib.metadata`, `tomllib`) | No new runtime dependency |

**New dependencies introduced:**
- `hatchling` (build-system requirement only, not a runtime dependency) — builds the wheel with precise include and exclude rules.

**Dependencies explicitly rejected:**
- `setuptools` — package-data and exclusion of top-level directories needs more configuration and a MANIFEST for non-Python files.
- `importlib.resources` based loaders or a deep package refactor — out of scope and would force rewriting script imports.

---

## Project / Module Structure

```
cicadas/
├── pyproject.toml                       # [MODIFIED] build-system, [project.scripts], wheel include/exclude, version 1.3.0
├── README.md                            # [MODIFIED] quick start, version
├── release-notes.md                     # [MODIFIED] 1.3.0 entry
├── src/cicadas/
│   ├── __init__.py                      # [NEW] empty marker so the directory is an importable package
│   ├── _cli.py                          # [NEW] console entry: adds scripts/ to sys.path, calls cicadas.main
│   ├── SKILL.md                         # [MODIFIED] PATH note
│   ├── headless/HEADLESS.md             # [MODIFIED] PATH note
│   └── scripts/
│       ├── cicadas.py                   # [MODIFIED] --version
│       ├── command_registry.py          # [MODIFIED] register install-skill
│       └── install_skill.py             # [NEW] install, update, link, uninstall logic
└── tests/
    ├── test_install_skill.py            # [NEW] real temp HOME tests
    ├── test_packaging.py                # [NEW] wheel contents and clean-venv smoke test
    └── test_headless_markers (existing) # [MODIFIED only if the PATH note requires it]
```

**Key structural decisions:**
- The wheel's package `cicadas` maps one-to-one to `src/cicadas/`, so the installed directory is itself a valid skill directory (it contains SKILL.md and passes `validate-skill`).
- Wheel includes everything under `src/cicadas/` except `__pycache__`; sdist and wheel exclude `tests/`, `evals/`, `.cicadas/` and `.cicadas-skill/`.
- The installed skill folder (from `install-skill`) excludes `__pycache__` and `_cli.py`/`__init__.py` are harmless but copied; only the documented skill content matters to agents.

---

## Architecture Decisions (ADRs)

### ADR-1: Package the skill directory as-is and shim the import path

**Decision:** Ship `src/cicadas/` as package `cicadas`; the console script targets `cicadas._cli:main`, which inserts `<package>/scripts` at the front of `sys.path` and returns `cicadas.main()` from the existing module.

**Rationale:** Script modules import each other by flat name (`import tracing`, `from utils import ...`). A shim preserves this and the checkout workflow with a few lines, honoring the non-goal of a deep refactor. Alternative considered: rewriting to relative package imports, rejected because it changes every script and breaks direct execution. Alternative: installing scripts as top-level modules via packages config, rejected because it pollutes site-packages with generic names such as `utils` and `check`.

**Affects:** `pyproject.toml`, `src/cicadas/_cli.py`, all script dispatch.

---

### ADR-2: hatchling as build backend

**Decision:** Use `hatchling` with `[tool.hatch.build.targets.wheel]` packages set to `src/cicadas` and an explicit exclude list.

**Rationale:** It includes non-Python files in listed packages by default and supports explicit excludes, which satisfies the wheel-content acceptance criteria with the least configuration. Alternative: setuptools with package-data globs, rejected as more fragile for nested markdown and template directories.

**Affects:** `pyproject.toml`, packaging tests.

---

### ADR-3: Install-skill sources the skill from the running package

**Decision:** The source directory is the parent of the scripts directory (`Path(__file__).resolve().parent.parent`), i.e. the installed package or the checkout's `src/cicadas`. The default install copies it; `--link` symlinks the destination to it.

**Rationale:** One code path works from a wheel and from a checkout, with no network. Alternative: download from GitHub like `install.sh`, rejected because it needs network and can drift from the installed version. A symlink to a pipx venv path breaks after the tool is reinstalled or moved, so `--link` is documented as intended for checkouts and editable installs.

**Affects:** `install_skill.py`, README.

---

### ADR-4: Stamp-based ownership

**Decision:** Copy installs write `.cicadas-install.json` containing version, source path, mode and an install timestamp. Symlink installs are owned if the link target resolves to a path inside a Cicadas skill (a directory containing SKILL.md named by its stamp-less layout); because a symlink cannot hold a stamp, a sidecar is not used and `--uninstall` removes a symlink only when it points at the current source directory. Anything else is foreign and only touched with `--force`.

**Rationale:** The requirement says uninstall removes only stamped installs and foreign content is never overwritten. Alternative: a central manifest in the home directory, rejected as extra state that can desync. Symlinks created by the command point at this package's skill directory, which is a verifiable condition.

**Affects:** `install_skill.py`, uninstall and update logic.

---

### ADR-5: Version resolution

**Decision:** `--version` reads `importlib.metadata.version("cicadas")`; on `PackageNotFoundError` it parses `pyproject.toml` two levels above the package with `tomllib`, and if that is missing prints `unknown`. The stamp uses the same helper.

**Rationale:** Metadata is authoritative for installed wheels; the pyproject fallback covers checkouts. Alternative: a hard-coded `__version__` constant, rejected because it adds a third place to keep in sync.

**Affects:** `cicadas.py`, `install_skill.py`.

---

## Data Models

### New Models

Install stamp, written as JSON to `<skill-dir>/.cicadas-install.json`:

```json
{
  "schema_version": 1,
  "name": "cicadas",
  "version": "1.3.0",
  "source": "/path/to/site-packages/cicadas",
  "mode": "copy",
  "installed_at": "2026-12-24T00:00:00Z"
}
```

Per-agent result object used for text and `--json` output:

```json
{"agent": "codex", "action": "installed", "path": "/home/u/.codex/skills/cicadas", "reason": null}
```

**Key field decisions:**
- `source` records where the copy came from so `--update` can tell a different source apart from a different version.
- `action` is one of `installed`, `updated`, `linked`, `unchanged`, `outdated`, `skipped`, `removed`, with a `would` prefix variant for `--dry-run`.

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| `pyproject.toml` | Add build-system, scripts entry, wheel config, version 1.3.0 | No |
| Registry and `.cicadas/` state | None | No |

### Schema / Migration Notes

None. Stamp `schema_version` allows future change. Rolling back is removing the package; installed skill folders remain usable and can be removed by `--uninstall` from the same or an older checkout only if it supports the command, otherwise by deleting the stamped folder.

---

## API & Interface Design

### New Endpoints / Commands

```
cicadas install-skill --agent LIST [--link] [--update] [--force] [--dest DIR]
                      [--project] [--dry-run] [--json] [--uninstall]
LIST:     comma-separated names from claude-code, codex, antigravity, rovodev, cursor, or all
--dest:   overrides the skills root for the selected agents (skill lands in DIR/cicadas)
--project: required for cursor; writes .cursor/rules/cicadas.mdc in the current directory
Output:   one line per agent (text) or one JSON object with a results list (--json)
Exit:     0 success including skips; 1 unknown agent, cursor without --project, bad flag combination, or write error
Errors:   unknown agent lists the supported names on stderr
```

```
cicadas --version
Output: cicadas 1.3.0
Exit:   0
```

Destination resolution: claude-code `HOME/.claude/skills`, codex `CODEX_HOME` or `HOME/.codex` plus `skills`, antigravity `HOME/.agents/skills`, rovodev `HOME/.rovodev/skills`; `HOME` is read from the environment at call time (not `Path.home()` cached values) so tests can redirect it. With `all`, cursor is skipped with a note unless `--project` is given.

Decision table for one target `T` (copy mode):

| State of T | Default | `--update` | `--force` |
|------------|---------|------------|-----------|
| absent | install | install | install |
| stamped, same version and source, files identical | unchanged | unchanged | unchanged |
| stamped, different version or source | outdated (left alone) | updated | updated |
| symlink pointing at this source, copy mode requested | skipped (reason given) | skipped | replaced |
| foreign directory or symlink | skipped | skipped | replaced |

Link mode follows the same table with a symlink to the source as the desired state; an existing correct symlink is `unchanged`. Uninstall removes stamped directories and symlinks pointing at the current source; others are `skipped`. Replacement removes the old path only after the new copy is staged in a temporary sibling directory and renamed, so a failed copy leaves the old install intact.

### Interface Contracts

```python
def install_skill_main(argv: list[str]) -> int: ...
def resolve_targets(agents: list[str], env: Mapping[str, str], dest: Path | None, project: bool) -> list[Target]: ...
def package_version() -> str: ...
```

`_cli.main()` returns the integer from `cicadas.main()`; the console script wraps it in `sys.exit`.

### Backward Compatibility

No existing command, flag or exit code changes. `python src/cicadas/scripts/cicadas.py` keeps working. `install.sh` is untouched. The only visible change to existing text is the added PATH note in two markdown files.

---

## Implementation Patterns & Conventions

### Naming Conventions

| Construct | Convention | Example |
|-----------|-----------|---------|
| Functions | snake_case | `resolve_targets()` |
| Classes | PascalCase | `Target` |
| Constants | UPPER_SNAKE | `STAMP_NAME` |
| Files | snake_case.py | `install_skill.py` |

### Error Handling Pattern

```python
try:
    stage_copy(source, staged)
except OSError as exc:
    print(f"error: could not write {target}: {exc}", file=sys.stderr)
    return 1
```

**Rules:**
- Never leave a half-written install: stage then rename.
- Validate all agent names before touching the filesystem so one bad name changes nothing.
- Every failure message names the path and the cause.

### Testing Pattern

```python
class InstallSkillTest(CicadasTest):
    def test_idempotent(self) -> None:
        env = {**os.environ, "HOME": str(self.tmp_home)}
        first = subprocess.run([sys.executable, str(SCRIPT), "install-skill", "--agent", "claude-code"], env=env)
        ...
```

**Coverage expectations:** all rows of the decision table, all five agents, dry-run, json, uninstall; wheel content and clean-venv smoke test.
**Mocking strategy:** none; real temp HOME, real files, real wheel build and virtualenv. Packaging tests skip with a clear reason if the build backend cannot be obtained offline.

All new Python follows repository preferences: imports at the top, type hints on signatures and variables, the shared logging format where logging is used, ruff line length 150.

---

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Overwriting user files | Stamp ownership, refuse without `--force`, stage-then-rename |
| Path traversal via `--dest` or agent names | Agent names validated against a fixed allowlist; destinations resolved and the final component fixed to `cicadas` |
| Destructive uninstall | Removes only stamped dirs or links to this source; never recursive delete on a symlink target |
| Supply chain | No runtime dependency added; the build-time backend is pinned by lower bound in `build-system.requires` |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| Install time | Under a few seconds | Copy a small tree of markdown and scripts, ignoring `__pycache__` |
| Command startup | No regression | `_cli` only edits sys.path; `install_skill` imported lazily by the registry handler |

### Observability

- **Logs:** per-agent result lines as in the operator experience; errors on stderr.
- **Metrics:** none.
- **Traces:** existing `tracing` wrapper in `command_registry` applies to the new command if the dispatcher wraps subcommands; no new spans.

---

## Implementation Sequence

1. **Packaging foundation** *(blocking)* — `pyproject.toml` build config, `__init__.py`, `_cli.py`, version helper, `--version`; verify a wheel installs and `cicadas status` and `headless configure` run in a clean venv.
2. **install-skill core** *(depends on 1)* — target resolution, copy and stage, stamp, decision table, link, update, uninstall, dry-run, json, cursor rule file; register in `command_registry`.
3. **Docs and instructions** *(depends on 1)* — PATH notes in SKILL.md and HEADLESS.md, README quick start, install.sh description, release notes, version 1.3.0; keep `validate-skill` and the marker test green.
4. **Testing** *(parallel with 2 and 3)* — install-skill tests against a temp HOME, wheel content test, clean-venv smoke test, version consistency test.
5. **Polish** *(depends on 2 and 3)* — message wording, ruff check and format, full suite.

**Parallel work opportunities:** Documentation (step 3) and install-skill (step 2) can proceed in parallel once the packaging foundation exists.

**Known implementation risks:**
- Hatchling might need network access when tests build the wheel; spike it first and have the tests skip cleanly.
- Skill-relative paths inside scripts may assume a checkout; the clean-venv smoke test runs `headless configure` and `validate-skill` to flush these out early.
- A symlink created by `--link` into a pipx venv breaks on reinstall; document it as a checkout feature.

## Implementation Deviations (Reflect)

- `_cli.py` loads `scripts/cicadas.py` by file path under a private module name (not `import cicadas`), which would resolve to the package itself (reviewer note confirmed).
- `package_version()` lives in `scripts/utils.py`. `src/cicadas/scripts/hooks` is the hooks folder; there is no `cicadas/hooks`.
- `install_skill.py` stamp carries a `tree_hash` of the skill tree so "files identical" is a content comparison. `--dest` accepts exactly one agent. `outdated` and `skipped` exit 0.
- Hatchling requirement is `hatchling>=1.21`.
- Version is 1.3.0. The two-line PATH notes changed the skill hash, so the headless evals were re-run (full6, F1 0.903) to refresh the acceptance record.
