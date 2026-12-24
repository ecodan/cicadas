---
summary: "Make Cicadas installable once per machine (pipx/uv tool/pip) with a `cicadas` console command, add `cicadas install-skill` to copy or link the bundled skill into each coding agent's user-level skills folder, add `--version`, add a PATH note to SKILL.md and HEADLESS.md, document a quick start, and release 1.3.0. Success: a clean venv wheel install gives a working `cicadas`, install-skill is idempotent and reversible under a temp HOME, and all existing plus new tests pass."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the packaging, console command, install-skill, or version work for global install."
  - "When downstream Tech Design, Approach, or Tasks need the approved technical problem statement."
depends_on: []
modules:
  - "pyproject.toml"
  - "src/cicadas/scripts/cicadas.py"
  - "src/cicadas/scripts/command_registry.py"
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/headless/HEADLESS.md"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  users_operators: "## Users and Operators Affected"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
  open_questions: "## Open Questions"
next_section: "Open Questions"
---

# Technical Brief: packaging-global-install

## Progress

- [x] Problem Statement
- [x] Goals and Non-Goals
- [x] Affected Modules
- [x] Users and Operators Affected
- [x] Success Criteria
- [x] Functional Requirements and Acceptance Criteria
- [x] Risks and Rollback
- [x] Observability and Testing Expectations
- [x] Open Questions

## Problem Statement

Cicadas is installed per project by `install.sh`, which downloads the skill into `.cicadas-skill/cicadas/` and symlinks it into agent folders. Maintainers also point `~/.claude/skills/cicadas` at a source checkout. There is no `cicadas` command on PATH, every skill instruction spells out `python <cicadas-dir>/scripts/cicadas.py`, and each agent must be wired up by hand in each project. This does not scale across projects and agents. The target is two commands once per machine (a pipx or uv tool install, then `cicadas install-skill --agent all`), then `cicadas init` once per project.

## Goals and Non-Goals

### Goals

- A `pip`, `pipx` or `uv tool` install of this repository builds a wheel and exposes a `cicadas` console command equivalent to running `cicadas.py` today, including `headless`.
- The wheel carries the whole skill so it can be installed from the package.
- `cicadas install-skill` installs the bundled skill into each supported agent's user-level skills folder, idempotently and reversibly.
- Skill docs work when only the `cicadas` command is on PATH.
- `cicadas --version` reports the package version; the release is 1.3.0.

### Non-Goals

- Publishing to PyPI.
- Changing the behavior of any existing command.
- Rewriting script imports into a deep package layout beyond what the console command needs.
- Rewriting existing instructions in SKILL.md or HEADLESS.md (only a short note is added).
- Removing or changing `install.sh` (it stays as the per-project alternative).

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `pyproject.toml` | Modify | Add build backend, `cicadas` console script, package data for the whole skill, exclude tests/evals/.cicadas, version 1.3.0 |
| `src/cicadas/scripts/cicadas.py` | Modify | Add `--version` and a console entry point; must still run directly from a checkout |
| `src/cicadas/scripts/command_registry.py` | Modify | Register the `install-skill` subcommand |
| `src/cicadas/scripts/install_skill.py` | Add | New install-skill implementation |
| `src/cicadas/SKILL.md` | Modify | Short PATH note near the top |
| `src/cicadas/headless/HEADLESS.md` | Modify | Short PATH note near the top |
| `tests/` | Add/modify | New install-skill and wheel-content tests; headless marker test updated only as needed |
| `README.md`, `release-notes.md` | Modify | Quick start before Installation section; install.sh described as per-project alternative; release note; version 1.3.0 |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| New user | Installs once per machine, then only runs `cicadas init` per project |
| Existing per-project user | `install.sh` keeps working unchanged |
| Maintainer | Can use `--link` to point agent skills at a source checkout instead of manual symlinks |
| Coding agents (Claude Code, Codex, Antigravity, Rovodev, Cursor) | Find the skill in their user-level folder; may call `cicadas` directly |

## Success Criteria

- A wheel built from the repo installs in a clean virtualenv and provides a working `cicadas` command.
- `install-skill` is idempotent, refuses to clobber foreign installs, and uninstalls only stamped installs.
- The wheel contains the full skill and excludes tests, evals and `.cicadas/`.
- No existing command changes behavior; the full existing suite passes plus new tests using real temp directories and no mocks.

## Functional Requirements and Acceptance Criteria

### FR-1: Installable package

- **Requirement:** `pip`, `pipx` and `uv tool` installs build a wheel with a build backend and expose a `cicadas` console command behaving like `python src/cicadas/scripts/cicadas.py` (all subcommands, including `headless`). The wheel contains `SKILL.md`, `implementation.md`, `emergence/`, `templates/`, `rubrics/`, `headless/`, `hooks` and the scripts, and not `tests/`, `evals/` or `.cicadas/`. Scripts keep working when run directly from a checkout.
- **Acceptance criteria:**
  - Building the wheel and listing its files shows every named skill item and no path under `tests/`, `evals/` or `.cicadas/`.
  - In a clean temporary virtualenv, installing the wheel puts `cicadas` on PATH, and `cicadas init` then `cicadas status` succeed in a fresh git repository.
  - `cicadas headless configure` runs from the installed command.
  - `python src/cicadas/scripts/cicadas.py status` still works from a checkout.

### FR-2: install-skill command

- **Requirement:** `cicadas install-skill --agent <list|all> [--link] [--update] [--dest DIR] [--dry-run] [--json]` installs the bundled skill to `claude-code` (`~/.claude/skills/cicadas`), `codex` (`$CODEX_HOME/skills/cicadas`, default `~/.codex/skills/cicadas`), `antigravity` (`~/.agents/skills/cicadas`) and `rovodev` (`~/.rovodev/skills/cicadas`). `cursor` has no user-level folder, so it requires `--project` and writes `.cursor/rules/cicadas.mdc` (a copy of `SKILL.md`) in the current project. The default copies the skill and writes a `.cicadas-install.json` stamp with version and source; `--link` makes a symlink. Re-running is idempotent. `--update` replaces an older copy; without it a different existing install is left alone and reported. An existing symlink or directory the command did not create is never overwritten without `--force`. `HOME` and `CODEX_HOME` are honored. Unknown agent names exit 1 and list supported agents. Success exits 0.
- **Acceptance criteria:**
  - With `HOME` set to an empty temp directory, `--agent claude-code,codex` creates both folders, each containing `SKILL.md`, `emergence/`, `rubrics/`, `headless/` and the stamp; exit code 0.
  - A second identical run changes no file contents or modification state and exits 0.
  - With `CODEX_HOME` set, the codex install lands under it.
  - `--link` creates a symlink; `--dry-run` writes nothing; `--json` prints parseable JSON.
  - A pre-existing unstamped directory or foreign symlink is untouched without `--force`; an older stamped copy is replaced only with `--update`.
  - `--agent cursor` without `--project` fails with a clear message; with `--project` it writes `.cursor/rules/cicadas.mdc` identical to `SKILL.md`.
  - `--agent bogus` exits 1 and the output lists the supported agents.

### FR-3: Uninstall

- **Requirement:** `cicadas install-skill --uninstall` removes only installs that carry the stamp.
- **Acceptance criteria:**
  - After an install, `--uninstall` removes the stamped folders and exits 0.
  - An unstamped directory at the target path is left in place and reported.

### FR-4: Location-independent instructions

- **Requirement:** `SKILL.md` and `HEADLESS.md` gain a short note near the top saying that when `cicadas` is on PATH, run `cicadas <subcommand>` wherever the docs show `python <cicadas-dir>/scripts/cicadas.py <subcommand>`. Existing instructions are not rewritten.
- **Acceptance criteria:**
  - Both files contain the note within their opening section.
  - `cicadas validate-skill src/cicadas` passes.
  - The headless gate-marker test passes (modified only as needed for the new note).

### FR-5: Version flag

- **Requirement:** `cicadas --version` prints the package version from package metadata, with a fallback for source checkouts.
- **Acceptance criteria:**
  - From the installed wheel, `cicadas --version` prints 1.3.0.
  - From a checkout without installed metadata, `python src/cicadas/scripts/cicadas.py --version` prints a version without error.

### FR-6: Documentation and version

- **Requirement:** README gets a first-project quick start (install, install-skill, init, start an initiative, headless pointer) before the current Installation section. `install.sh` stays and is described as the per-project alternative. `release-notes.md` records the change. Version is 1.3.0 in `pyproject.toml` and README.
- **Acceptance criteria:**
  - README quick start appears before the Installation heading and mentions all five steps.
  - README and `pyproject.toml` both state 1.3.0.
  - `release-notes.md` has a 1.3.0 entry describing the change.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| Scripts import each other as top-level modules, so the console entry point cannot import them once installed | Med | High | Package the scripts so they are importable and test the entry point in a clean venv | Revert the pyproject change; `install.sh` still works |
| Wheel omits non-Python skill files (markdown, templates, rubrics) | Med | High | Explicit package-data configuration plus a test that inspects wheel contents | Revert pyproject packaging config |
| Installed scripts locate skill files (templates, rubrics) relative to a checkout layout and break from site-packages | Med | High | Test `headless` and `validate-skill` from the installed wheel | Revert; document checkout use |
| install-skill overwrites a user's own skill folder or symlink | Low | High | Stamp-based ownership; refuse without `--force`; tests for foreign dirs and symlinks | `--uninstall` for stamped installs; no data loss since foreign targets are untouched |
| Version drift between pyproject, README and the fallback | Low | Low | A test compares versions | Fix the strings |

## Observability and Testing Expectations

- **Observability:** `install-skill` reports per-agent status (installed, unchanged, updated, skipped, removed) in text and in `--json`; failures use exit code 1 with a message naming the cause.
- **Tests:** Unit-style tests on real temporary directories (no mocks) for install-skill behaviors in FR-2 and FR-3, including HOME and CODEX_HOME handling; a test that builds the wheel and checks its contents; a test that installs the wheel in a temporary venv and runs `cicadas --version`, `init`, `status` and `headless configure`; the existing suite including the headless marker test and `validate-skill`.
- **Manual verification:** Run the two-command quick start on a machine with no prior install and confirm each agent sees the skill.

## Open Questions

- Does building the wheel in tests require network access for the build backend? Owner: implementer; resolved during Tech Design, tests skip with a clear reason if the backend is unavailable.
