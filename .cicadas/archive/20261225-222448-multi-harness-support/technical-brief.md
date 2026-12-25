---
summary: "Replace the hard-coded four-agent installer in install_skill.py with a data-driven harness registry (user and project paths, aliases, shared-path groups, vendor source and verification date). Support every vendor-confirmed Agent Skills harness plus a generic .agents/skills target, fix the Cursor and Antigravity targets, install each shared directory once, add detection and a doctor check, and update docs. Existing flags and the five existing agent names stay backward compatible."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the multi-harness install initiative: goals, module scope, acceptance criteria, risks, rollback, and tests."
  - "When Tech Design, Approach, or Tasks need the approved technical problem statement without loading a product PRD."
depends_on: []
modules:
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/command_registry.py"
  - "tests/test_install_skill.py"
  - "README.md, src/cicadas/README.md, release-notes.md, docs/"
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

# Technical Brief: Multi-harness skill installation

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

`cicadas install-skill` installs the Cicadas skill into only four user-level agent folders (`claude-code`, `codex`, `antigravity`, `rovodev`) plus a project-level Cursor rule. The targets are a hard-coded dictionary in `resolve_targets`, so every new harness needs a code change. Meanwhile the Agent Skills format (a folder containing `SKILL.md`) has become a cross-vendor convention: clients scan their own folder plus the shared `.agents/skills/` at user and project level. Gemini CLI and OpenCode document this directly, and many other harnesses are reported to follow it.

The current targets are also suspect. The Cursor install writes `SKILL.md` verbatim as a `.mdc` rule, whose frontmatter is not valid rule frontmatter, and omits the scripts the skill references. The Antigravity target (`~/.agents/skills`) is the shared path rather than a documented Antigravity path. Codex's vendor documentation lists `~/.agents/skills` as its user path and does not mention the `~/.codex/skills` path the installer uses. Cursor documents native skill folders (`.cursor/skills/`, `~/.cursor/skills/`), so the rule-file workaround is unnecessary. The Rovo Dev path is unverified. Installing into several agents that read the same directory can produce duplicate or shadowed skills. Users of other harnesses cannot install the skill at all except by manual copying.

## Goals and Non-Goals

### Goals

- A data-driven registry of harness targets so adding or correcting a harness is a data edit with a cited source.
- Install support for every harness whose paths are confirmed by vendor documentation, plus a generic shared-convention target for unknown or future harnesses.
- Project-scope installs for every harness, not only Cursor.
- A correct Cursor target.
- Each physical directory is written once even when several selected agents resolve to it.
- Detect which harnesses are present on the machine, and report install health (present, current, shadowed).
- Documentation listing each supported harness with its verified path and verification date.

### Non-Goals

- Orca support of any kind (both the stablyai/orca orchestrator and the okikorg orca-harness agent). The Builder removed it from scope for this initiative.
- Changing the skill's content, lifecycle behavior, or the `.cicadas/` state.
- Writing to harness configuration files other than the skills or rules directory.
- Network access at install time. Path verification happens during development and is recorded in the registry.
- Installing or managing the harnesses themselves.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/install_skill.py` | Modify: registry-driven target resolution, project scope for all agents, dedupe, detect, doctor | Keep CLI flags and exit codes backward compatible |
| `src/cicadas/scripts/command_registry.py` | Modify: help text for install-skill (and a doctor entry only if it becomes a subcommand) | One-line registry entry today |
| `tests/test_install_skill.py` | Modify: tests per target, scope, dedupe, detect, doctor, uninstall | Real temp HOME and project dirs, no mocks |
| `README.md`, `src/cicadas/README.md`, `release-notes.md`, `docs/` | Modify: supported-harness table, flags, verification dates | Use the update-docs skill at the end |
| `src/cicadas/scripts/utils.py` | Possibly unchanged | `package_version` is already imported by the installer |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Developer using a currently supported agent | Same commands keep working; some install locations may change where the current path was wrong, with an `--update` path that moves the install |
| Developer using a newly supported harness | Can run `install-skill --agent NAME` for user or project scope, or `--agent detected` |
| Maintainer adding a harness | Edits one registry entry with a source URL and date instead of touching resolution code |
| Agents driven headless | Output stays machine readable via `--json`; new fields are additive |

## Success Criteria

- Every registry entry marked supported has a vendor documentation URL and a verification date, and at least one test installs to its user and project paths in a temp directory.
- `--agent all` writes each distinct directory exactly once and reports every agent served by it.
- The five existing agent names keep working with the same flags and exit codes, and the existing test suite passes unchanged except where a path was corrected deliberately.
- Entries without vendor confirmation are explicitly marked experimental and are not installed by `all`.
- `ruff check` is clean and new code carries type hints.

## Functional Requirements and Acceptance Criteria

### FR-1: Harness registry

- **Requirement:** Replace the hard-coded `roots` dict and `USER_AGENTS` / `ALL_AGENTS` tuples with a registry of typed entries holding: agent name, user skills path, project skills path, install kind, aliases, shared-path group, status (supported or experimental), vendor source URL, and verification date.
- **Acceptance criteria:**
  - A test enumerates the registry and fails for any supported entry missing a source URL or verification date.
  - Adding a registry entry in a test fixture makes `--agent NAME` resolve it with no change to resolution code.
  - Unknown agent names still exit 1 with a message listing valid names, before anything is written.

### FR-2: Harness coverage and generic target

- **Requirement:** Provide targets for Claude Code, Codex, Gemini CLI, OpenCode, Antigravity, Cursor, Rovo Dev, and each additional harness whose paths vendor documentation confirms during implementation, plus a generic `agents-shared` target for `~/.agents/skills` and `<project>/.agents/skills`.
- **Acceptance criteria:**
  - For each supported agent a test runs `install-skill --agent NAME` with a temp HOME and asserts the skill directory exists at the registry's user path and contains `SKILL.md`.
  - `--agent agents-shared` installs to `~/.agents/skills/cicadas`.
  - Harnesses lacking vendor confirmation exist as experimental entries, are accepted by explicit `--agent NAME`, and are skipped by `--agent all` with a note.

### FR-3: Project scope for all harnesses

- **Requirement:** `--project` installs into the project path for any agent that defines one, relative to the current working directory.
- **Acceptance criteria:**
  - With `--project` and a temp cwd, each supported agent's skill appears under its registry project path.
  - An agent with no project path exits 1 with a clear message when named explicitly, and is skipped with a note under `all`.
  - Uninstall with `--project` removes only installs Cicadas created.

### FR-4: Correct Cursor, Codex and Antigravity targets

- **Requirement:** Cursor installs the full skill directory under its native skills paths (`~/.cursor/skills/cicadas`, `<project>/.cursor/skills/cicadas`), replacing the `.mdc` rule install; a previously installed Cicadas rule is detected and offered for removal. Codex installs to its documented `~/.agents/skills` (user) and `.agents/skills` (project), and the old `~/.codex/skills` location is treated as legacy. Antigravity installs to its documented global and workspace paths, with the legacy global path kept as a secondary target.
- **Acceptance criteria:**
  - A test installs for Cursor and asserts `SKILL.md`, `scripts/` and `templates/` exist under the Cursor skills path.
  - Every relative path the installed Cursor skill references exists after install.
  - With a Cicadas-created `cicadas.mdc` rule present, `--update` removes it and doctor reports it as legacy; a rule Cicadas did not create is left alone.
  - A Codex install lands at `~/.agents/skills/cicadas` and is deduplicated with the Gemini CLI and shared targets.
  - Antigravity user and project installs land at the registry paths, and the legacy path is never written by an install.
  - An existing install at an old path is reported by doctor as `legacy`, with the exact command to install at the new path and then remove the old one.

### FR-5: Deduplicated installs

- **Requirement:** Targets are grouped by resolved directory. A directory shared by several selected agents is written once, and the result lists all agents it serves.
- **Acceptance criteria:**
  - `--agent codex,gemini-cli,agents-shared` with a temp HOME produces one install at `~/.agents/skills/cicadas`, and the JSON result lists all three agent names. OpenCode resolves to its own folder, so it is not part of this group.
  - `--agent all` never reports two installs at the same path.
  - Dry-run output shows the same grouping and writes nothing.

### FR-6: Harness detection

- **Requirement:** `--detect` lists harnesses that appear present (a config directory under HOME, or an executable on PATH) and `--agent detected` installs for exactly that set.
- **Acceptance criteria:**
  - With a temp HOME containing only `.gemini` and a PATH containing only a stub `opencode` executable, `--detect` reports exactly those two.
  - `--agent detected` with nothing detected exits 0 with a note and writes nothing.
  - Detection never creates or modifies files.

### FR-7: Install health check

- **Requirement:** A doctor check reports per target whether the install is present, current (matches the stamped version and tree hash), or shadowed by another copy with the same name in a higher-precedence location.
- **Acceptance criteria:**
  - A test with an outdated stamp reports `outdated`; a matching one reports `current`; an absent one reports `absent`.
  - A project install that shadows a user install is reported as shadowing, with both paths.
  - Exit code is non-zero only when `--strict` is passed and a problem is found.

### FR-8: Backward compatibility

- **Requirement:** Existing flags (`--link`, `--update`, `--force`, `--dest`, `--dry-run`, `--uninstall`, `--json`, `--project`) and the stamp format keep working, and existing installs are recognized.
- **Acceptance criteria:**
  - The existing `tests/test_install_skill.py` cases pass, except for cases that assert a path this initiative deliberately corrects, which are updated with the reason in the commit.
  - A stamp written by the previous version is read as owned by Cicadas.
  - JSON output keeps its existing keys; new keys are additive.

### FR-9: Documentation

- **Requirement:** README, `src/cicadas/README.md`, HOW-TO and release notes list each supported harness with user path, project path, and verification date, and explain `agents-shared`, `--detect`, and doctor.
- **Acceptance criteria:**
  - Every supported registry entry appears in the README table, checked by a test that compares registry names to the documented names.
  - Release notes describe the corrected Cursor and Antigravity targets and any migration step.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| A vendor path is wrong or changes, so the skill is installed where the agent does not read it | Med | Med | Cite vendor docs and a date per entry; mark unconfirmed entries experimental; doctor surfaces mismatches | Edit the registry entry; users re-run with `--update` |
| Correcting Antigravity or Cursor paths leaves an orphaned old install | Med | Low | Doctor reports old-path installs with a migration command; `--uninstall` still recognizes the stamp | Re-install to the old path with `--dest` |
| Dedupe hides an install a user expected at a harness-specific path | Low | Med | Result lists every agent served by a shared directory; `--no-dedupe` is not offered, but `--dest` still gives an explicit path | Revert the grouping function; installs remain valid |
| Detection false positives from leftover config directories | Med | Low | Detection only suggests; install still requires `--agent detected` | Remove the flag; no state is written by detection |
| Registry growth makes `all` install into many folders the user does not use | Med | Low | `all` installs only supported entries and dedupes; `detected` is the recommended way to limit to present harnesses | Narrow the `all` set in the registry |
| Skills installed in project scope reach untrusted-repo handling in a harness | Low | Med | Document that project installs are committed to the repo and that some harnesses gate project skills on trust | Uninstall with `--project --uninstall` |

## Observability and Testing Expectations

- **Observability:** The per-target result gains the agents it serves, the scope, and the registry status; `--json` exposes all of it. Doctor prints one line per target with a reason. No new log files.
- **Tests:** Unittest-style tests on real temp directories (temp HOME, temp project, stub executables on a temp PATH). Cover each supported target in both scopes, dedupe grouping, experimental skipping, detect, doctor states, Cursor output validity, uninstall ownership, backward-compatible stamps, and the registry-versus-README name check. Run the install-skill tests first, then the full suite, with `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/` (pytest also works where installed).
- **Manual verification:** On the maintainer's machine, install to at least Claude Code, Codex, and Gemini CLI, start each agent, and confirm the skill appears in its catalog. Antigravity and Cursor need the same check because their documentation is the least consistent.

## Open Questions

- Which additional harnesses (Windsurf, Goose, Cline, Roo Code, Kiro, Junie, Copilot, Amp) can be confirmed from vendor documentation rather than third-party lists during implementation? Owner: implementer. Urgency: before the registry is finalized; unconfirmed ones ship as experimental.
- Resolved during drafting: Cursor supports native skills (`.cursor/skills/`, `~/.cursor/skills/`, per cursor.com/docs/skills), so the `.mdc` rule form is retired. Codex documents `~/.agents/skills` as its user path (learn.chatgpt.com/docs/build-skills).
- Should the legacy `~/.codex/skills` install be migrated automatically on `--update`, or only reported by doctor? Owner: implementer. Urgency: before Tech Design; default is report only, with an explicit migrate command.
