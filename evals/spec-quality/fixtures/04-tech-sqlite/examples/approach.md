---
summary: "One partition, feat/sqlite-storage, swaps the JSON backend for SQLite inside storage.py. Safety comes from atomic ID reservation, saving only rows changed since load, and a one-time transactional JSON import. cli.py and billing stay unchanged; the JSON file is only read."
phase: "approach"
when_to_load:
  - "When starting the feature branch or reviewing partition scope and storage design decisions."
  - "When checking acceptance criteria for the SQLite migration."
depends_on:
  - "technical-brief.md"
modules:
  - "src/tasktracker/storage.py"
  - "tests"
  - "README.md"
  - "docs/architecture.md"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "done"
---

# Approach: SQLite Task Storage

## Strategy

Replace the backend in place, in a single partition. The backend, the import and the concurrency guarantees must ship together.

**Schema**

- `tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT, prio TEXT NOT NULL, done INTEGER NOT NULL, owner TEXT NOT NULL, tags TEXT NOT NULL)`, with `due` as an ISO date and `tags` as a JSON array.
- `meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)`, holding `json_imported` and `last_id`.

**Connections**

- Use `isolation_level=None`, explicit `BEGIN IMMEDIATE` for every write, and a 30 s busy timeout.
- Close connections explicitly; `with connection` does not close them.
- Keep the default rollback journal.

**Interface behavior**

- `Storage(path=DEFAULT_PATH)`: `path` is now the database, and the legacy file is `path.with_suffix(".json")`.
- `load()` returns tasks ordered by ID and records an immutable snapshot of each row on the instance.
- `save(tasks)` compares against that snapshot in one transaction:
  - IDs not in the snapshot are inserted with a plain `INSERT`, so a collision raises instead of overwriting.
  - Changed rows are updated.
  - Unchanged rows are not written.
  - IDs in the snapshot but missing from the list are deleted.
  - The snapshot is refreshed only after commit.
- `next_id(tasks)` reserves an ID in a write transaction: one more than the largest of `last_id`, the database maximum ID and the passed list's maximum ID. It stores the result in `last_id`. A reserved but unsaved ID leaves a gap, which is acceptable.

**Import**

The constructor runs one `BEGIN IMMEDIATE` transaction that creates the tables, checks `json_imported`, imports the JSON if present, sets the marker and commits. Use `execute`, not `executescript`, which would commit early. Any failure rolls back and raises an error naming the JSON path. The marker is also set when no JSON file exists.

## Partitions (Feature Branches)

### Partition 1: SQLite storage → `feat/sqlite-storage`
**Modules**: `src/tasktracker/storage.py`, `tests`, `README.md`, `docs/architecture.md`
**Scope**: SQLite backend, one-time import, concurrency and rollback tests, documentation. `cli.py` is expected to stay unchanged. `src/tasktracker/billing/` must not change.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- setup: `pip install -e .` (pytest must be available in the development environment)
- run: `HOME=$(mktemp -d) tt list`
- test: `python -m pytest`

#### Acceptance Criteria
- [ ] With a temporary `HOME`, `tt add "A"` then `tt list` exits 0, lists `A`, and creates `.tasktracker/tasks.db`.
- [ ] The round-trip test preserves every `Task` field, and the omitted-task test confirms removal.
- [ ] Two processes running 50 `tt add` each all exit 0 and leave 100 tasks with distinct IDs and all titles.
- [ ] The two-instance test keeps both new tasks, and a stale save does not revert `done`.
- [ ] A seeded `tasks.json` is imported once, including when two processes start together and after all database tasks are removed.
- [ ] Invalid JSON, a malformed record and duplicate IDs each exit non-zero, name the JSON path, import nothing, and succeed on rerun after repair.
- [ ] `tasks.json` bytes and modification time are unchanged after import, `add` and `done`; with no JSON file, none is created.
- [ ] `git diff` against the base branch shows no change under `src/tasktracker/billing/`, to `cli.py`, or to `dependencies` in `pyproject.toml`.
- [ ] The README rollback text covers both the missing post-migration changes and re-upgrade behavior. <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. Add tests for the interface, stale writers, import and failures.
2. Implement the SQLite backend and import in `storage.py`.
3. Add the multi-process tests.
4. Update the README and architecture notes.

## Sequencing

There is one partition, so there are no cross-partition dependencies.

### Partitions DAG

```yaml partitions
- name: feat/sqlite-storage
  modules: [src/tasktracker/storage.py, tests, README.md, docs/architecture.md]
  depends_on: []
```

## Migrations & Compat

- Migration is automatic on the first command that opens storage. `tasks.json` is only read.
- Rollback: reinstall 0.3.0, which reads the untouched JSON. Tasks added or completed after migration are not there; keep `tasks.db` to recover them.
- Re-upgrading does not re-import. Moving `tasks.db` aside forces a fresh import but leaves SQLite-only changes in the moved file.
- Stop old `tt` processes before upgrading; writes they make after the import are not picked up.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Concurrent first runs import twice | Marker check and import share one write transaction |
| Snapshot shares mutable `Task` or `tags` objects and misses changes | Store serialized tuples, not object references |
| Multi-process test passes by luck | Also test the interleaving deterministically with two instances |
| Two processes change the same field of one task | Last writer wins. The CLI only sets `done` to true, so this is harmless today |

## Alternatives Considered

- **File lock around the JSON:** rejected because the request calls for SQLite.
- **Delete and reinsert all rows in `save`:** rejected because it still loses concurrent tasks.
- **Upsert every passed row:** rejected because stale rows would revert other processes' changes.
- **New `add` method or CLI-held transaction:** rejected to keep the existing interface.
