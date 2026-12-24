---
summary: "Remove the unadopted optional code graph / tree-sitter subsystem (~6.5k lines incl. tests) from Cicadas as v1.1.0. Graph is a leaf subsystem; canon-first routing, scan-repo and adaptive canon slices are unchanged. Success = no graph code, CLI command, extra, tracked state or prompt/doc guidance remains; tests and ruff pass."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the scope, acceptance criteria, risks, rollback, and tests for removing the code graph."
  - "When downstream Tech Design, Approach, or Tasks need the approved technical problem statement."
depends_on: []
modules:
  - "src/cicadas/scripts/graph*"
  - "src/cicadas/scripts/utils.py"
  - "src/cicadas/scripts/command_registry.py"
  - "src/cicadas/scripts/scan_repo.py"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/emergence/"
  - "src/cicadas/templates/"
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

# Technical Brief: remove-code-graph

Requirements source: `requirements.md`.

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

The optional code graph (`graph*.py`, tree-sitter extractors, SQLite store, Java semantic harness) is ~6.5k lines including tests and has not been adopted. This repo's `usage.jsonl` has 6 events (3 build, 2 status, 1 doctor; zero queries) and no other project has built `.cicadas/graph/`. It adds graph guidance to SKILL.md, three emergence prompts, templates and docs, an optional dependency extra, and ongoing maintenance cost. Canon-first routing already works without it, so removal loses no capability anyone relies on.

## Goals and Non-Goals

### Goals

- Remove all graph code, tests, fixtures, the `graph` CLI command, the `graph-treesitter` extra, and tracked graph state.
- Remove graph guidance from SKILL.md, emergence prompts, templates, docs and README/CLAUDE.md, leaving canon-first routing wording.
- Ship as v1.1.0 with a release-note entry.
- Keep the change recoverable (tag `pre-graph-removal`, pushed).

### Non-Goals

- Changing `scan_repo.py` or adaptive canon slices (kept as-is, aside from dropping the `graph_follow_on` stub).
- Making `install.sh --update` prune removed files (noted in release notes only).
- Editing canon on the branch (master only, post-merge) or rewriting archive/release-note history.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/graph*.py`, `graph_extract/`, `graph_tools/` | Remove | Pure graph; nothing outside imports them |
| `src/cicadas/scripts/utils.py` | Modify | Drop `sqlite3`, `GRAPH_*`, graph helpers; keep `classify_source_path`, `scale_exclusion_reason` |
| `src/cicadas/scripts/command_registry.py` | Modify | Drop `graph` CommandSpec; keep `scan-repo` |
| `src/cicadas/scripts/scan_repo.py` | Modify | Drop `graph_follow_on` stub |
| `src/cicadas/SKILL.md`, `emergence/{bug-fix,clarify,tweak}.md`, `templates/{routing-guide,area-map}.md` | Modify | Remove graph guidance; keep canon-first routing |
| `docs/`, `src/cicadas/README.md`, `CLAUDE.md`, `agents.md`, `release-notes.md` | Modify | Remove graph docs; add v1.1.0 entry |
| `tests/` | Remove/Modify | Delete graph tests and fixtures; fix `test_cli.py`, `test_templates.py` |
| `pyproject.toml`, `uv.lock` | Modify | Drop `graph-treesitter` extra and tree-sitter lock entries |
| `.cicadas/graph/`, `.cicadas/active/graph-quality-treesitter/` | Remove (git rm) | Tracked state; archive history kept |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Cicadas maintainer (Builder) | Smaller codebase and docs; `cicadas graph ...` commands gone |
| Implementation agents | No graph shortcuts in prompts; canon-first routing only (unchanged in practice) |
| Projects with vendored Cicadas | `install.sh --update` leaves stale `graph*` files; manual delete per release notes |

## Success Criteria

- No graph code, tests, fixtures, CLI command, optional extra, or tracked graph state remains.
- Grep sweep finds only documented false positives (mermaid, "paragraph"), archive history and release-note history.
- Full unittest suite and `ruff check` pass; `cicadas.py --help` omits `graph`; `scan-repo` works.
- v1.1.0 release-note entry published; ~6.6 MB tracked sqlite removed.

## Functional Requirements and Acceptance Criteria

### FR-1: Delete graph subsystem

- **Requirement:** Remove graph scripts, extractors, Java tool, tests, fixtures, tracked `.cicadas/graph/` and the orphan `graph-quality-treesitter` active dir.
- **Acceptance criteria:**
  - `ls src/cicadas/scripts | grep '^graph'` is empty.
  - `git ls-files .cicadas/graph .cicadas/active/graph-quality-treesitter tests/test_graph*.py tests/fixtures/java_calculator` is empty.

### FR-2: Trim shared code

- **Requirement:** Remove graph helpers/constants and `sqlite3` import from `utils.py`, the `graph` command from `command_registry.py`, `graph_follow_on` from `scan_repo.py`; keep scan helpers.
- **Acceptance criteria:**
  - `ruff check src/ tests/` is clean (no dangling imports).
  - `cicadas.py --help` does not list `graph`; `cicadas.py scan-repo` runs.

### FR-3: Remove graph dependency extra

- **Requirement:** Remove `graph-treesitter` from `pyproject.toml` and tree-sitter entries from `uv.lock`.
- **Acceptance criteria:** `grep -i tree.sitter pyproject.toml uv.lock` is empty.

### FR-4: Remove graph guidance and fix tests

- **Requirement:** Remove graph content from SKILL.md, prompts, templates, docs; update `test_cli.py` and `test_templates.py` to match.
- **Acceptance criteria:**
  - Grep sweep shows only documented exceptions.
  - Full test suite passes.

### FR-5: Release notes

- **Requirement:** Add a v1.1.0 Removals entry, including the manual-delete note for vendored installs; bump version where declared.
- **Acceptance criteria:** `release-notes.md` has a v1.1.0 entry mentioning the removal and the `scripts/graph*` / `scripts/graph_extract/` manual cleanup.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| Hidden coupling breaks a command | Low | Med | Research shows graph is a leaf; ruff + full tests | Revert PR or restore from tag |
| Over-deleting shared helpers | Low | Med | Keep `classify_source_path`, `scale_exclusion_reason`; scan tests | Revert PR |
| `uv.lock` drift (mirror 401) | Med | Low | Hand-edit or Builder runs `uv lock` | Revert lock file |
| Stale vendored copies keep graph files | High | Low | Release-note callout | None needed |
| Someone wants the graph back | Low | Low | Tag `pre-graph-removal` | `git checkout pre-graph-removal -- <paths>` |

## Observability and Testing Expectations

- **Observability:** None (removal). `cicadas.py --help` and unknown-command error are the observable surface.
- **Tests:** Existing suite (`PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/`), with graph tests removed and `test_cli.py` / `test_templates.py` adjusted; `tests/test_scan_repo.py` must stay green unchanged.
- **Manual verification:** Grep sweep; `cicadas init` and `status` smoke test in a temp git repo.

## Open Questions

- `uv.lock`: hand-edit or Builder runs `uv lock`? (Owner: Builder; low urgency — decide at implementation.)
