---
summary: "Replace the unlocked JSON task file with stdlib SQLite behind the existing Storage interface (load, save, next_id), so concurrent tt processes lose no tasks. Existing JSON data is imported once on first run, and the JSON file stays untouched for one release as the rollback source."
phase: "clarify"
when_to_load:
  - "When defining or reviewing technical initiative goals, module scope, acceptance criteria, risks, rollback, observability, and tests."
  - "When downstream Approach or Tasks need the approved technical problem statement."
depends_on: []
modules:
  - "src/tasktracker/storage.py"
  - "tests"
  - "README.md"
  - "docs/architecture.md"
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
next_section: "done"
---

# Technical Brief: SQLite Task Storage

## Problem Statement

`Storage` rewrites a single JSON file with no locking, and the file corrupts under concurrent writes. The CLI also follows a load, modify, save-everything pattern. Two processes can therefore compute the same ID, and the later save can overwrite the earlier one's changes.

Moving to SQLite alone does not fix this. If `save` still replaced every row with the caller's list, tasks would still be lost. ID allocation and `save` must both be safe under concurrency.

## Goals and Non-Goals

### Goals

- Store tasks in SQLite using the standard library `sqlite3`.
- Keep the `Storage` interface: `load`, `save`, `next_id`.
- Lose no tasks when two processes run `tt add` concurrently.
- Import existing JSON data on first run.
- Keep the JSON file untouched for one release.

### Non-Goals

- No new dependency.
- No changes to `src/tasktracker/billing/` (protected path).
- No new CLI commands or output changes.
- No export from SQLite back to JSON, and no re-import or merge after a rollback.
- No removal of the JSON file in this release.
- No support for old (JSON) and new (SQLite) versions running against the same data at once.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/tasktracker/storage.py` | Modify | SQLite backend and one-time import |
| `tests/test_storage.py` | Add | Interface, import and rollback tests |
| `tests/test_concurrency.py` | Add | Multi-process tests |
| `README.md` | Document | New data location and rollback procedure |
| `docs/architecture.md` | Document | Replace the JSON and no-locking description |
| `src/tasktracker/cli.py` | None expected | Calls the unchanged interface |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| `tt` user | Data moves to `~/.tasktracker/tasks.db` automatically. Commands behave the same. |
| Maintainer | Storage has a schema. Rolling back has the data consequence described under Risks and Rollback. |

## Success Criteria

- Concurrent `tt add` from two processes loses no tasks and produces no duplicate IDs.
- Existing JSON tasks appear after the first run with all fields preserved.
- The JSON file is byte-for-byte unchanged after import and later commands.
- `pyproject.toml` still declares `dependencies = []`.

## Functional Requirements and Acceptance Criteria

### FR-1: SQLite behind the Storage interface

- **Requirement:** `Storage` persists tasks with stdlib `sqlite3` and keeps the signatures of `load`, `save` and `next_id`. The default database is `~/.tasktracker/tasks.db`.
- **Acceptance criteria:**
  - A task with every field set (`due`, `prio`, `done`, `owner`, `tags`) is equal after `save` and a `load` from a new `Storage` instance.
  - A task loaded, then omitted from the list passed to `save`, is removed, as with the current replace-the-file behavior.
  - `add`, `list`, `done`, `invoice` and `overdue` run with `cli.py` unchanged.
  - `dependencies = []` remains in `pyproject.toml`.

### FR-2: Concurrency safety

- **Requirement:** Concurrent processes must not lose tasks, reuse IDs, or overwrite rows they did not change.
- **Acceptance criteria:**
  - Two processes each running 50 `tt add` commands at the same time all exit 0, leaving 100 tasks with 100 distinct IDs and every title present.
  - Two `Storage` instances that both `load` and call `next_id` before either saves get different IDs, and both tasks persist.
  - A save from a stale instance does not revert a `done` flag that another instance committed after the stale instance loaded.

### FR-3: First-run JSON import

- **Requirement:** On first run, existing `tasks.json` data (next to the database) is imported exactly once and atomically.
- **Acceptance criteria:**
  - All tasks and fields are imported, with missing optional fields taking the current defaults.
  - Later runs do not re-import, even if the JSON file changes or every task has been removed from the database.
  - Two processes starting together on a fresh database import each task once.
  - Invalid JSON, a malformed record or duplicate IDs make the command exit non-zero with an error naming the JSON path. Nothing is partially imported, and the next run retries.
  - With no JSON file, the store starts empty.

### FR-4: Rollback safety

- **Requirement:** The JSON file stays untouched for one release.
- **Acceptance criteria:**
  - The JSON file's bytes and modification time are unchanged after import, `add` and `done`.
  - The new code never creates, writes, renames or deletes `tasks.json`.
  - The README states how to roll back and that changes made after migration are not in the JSON file.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| Whole-list `save` overwrites concurrent changes | High if ported naively | High | Write only rows that changed since `load`; allocate IDs inside a write transaction | Reinstall 0.3.0 |
| JSON is already corrupt at upgrade | Med | High | Fail loudly, import nothing, leave the file for repair | Repair the file and rerun |
| Rollback hides tasks added or completed after migration | High on any rollback | Med | Document it. JSON holds only the pre-migration state | Keep `tasks.db` so those changes can be recovered |
| Upgrading again after a rollback ignores changes made in JSON meanwhile | Low | Med | Document it | Move `tasks.db` aside to force a fresh import, keeping it because it holds the SQLite-only changes |
| Lock wait exceeds the busy timeout | Low | Low | 30 s timeout; the command fails visibly, never silently | Rerun the command |

## Observability and Testing Expectations

- **Observability:** No new logs or output. Import and lock failures surface as errors with a non-zero exit code.
- **Tests:** pytest with temporary directories: round-trip, stale-writer, import, failed import, JSON-unchanged, and multi-process tests. No test touches the real home directory.
- **Manual verification:** Review the README rollback text.

## Open Questions

- When should `tasks.json` and the import code be removed? Owner: maintainer. Not urgent; no earlier than the release after this one.
