---
summary: "A single partition, feat/sqlite-storage: tests, SQLite backend with safe save and ID reservation, one-time JSON import, multi-process verification, docs and reviews, followed by the initiative boundary."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
  - "When checking partition progress, PR boundaries, or execution sequencing."
depends_on:
  - "technical-brief.md"
  - "approach.md"
modules:
  - "src/tasktracker/storage.py"
  - "tests"
  - "README.md"
  - "docs/architecture.md"
index:
  partition_one: "## Partition: feat/sqlite-storage"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/sqlite-storage"
---

# Tasks: SQLite Task Storage

## Partition: feat/sqlite-storage

- [ ] Add `tests/test_storage.py` cases for full-field round-trip, removal of omitted tasks, two-instance ID reservation and stale-save protection (FR-1, FR-2) <!-- id: 1 -->
- [ ] Add import tests: all fields and defaults, import only once, no JSON file, invalid JSON, malformed record, duplicate IDs, retry after repair (FR-3) <!-- id: 2 -->
- [ ] Add a test that `tasks.json` bytes and modification time are unchanged after import and saves, and that none is created when absent (FR-4) <!-- id: 3 -->
- [ ] Create the schema and connection handling in `storage.py`, with `DEFAULT_PATH` set to `tasks.db`, explicit close and a 30 s busy timeout (FR-1) <!-- id: 4 -->
- [ ] Implement the one-time transactional import in the `Storage` constructor, raising an error that names the JSON path on failure (FR-3, FR-4) <!-- id: 5 -->
- [ ] Implement `load` with snapshot, and `save` that inserts, updates and deletes only what changed (FR-1, FR-2) <!-- id: 6 -->
- [ ] Implement `next_id` as an atomic reservation; storage tests from tasks 1-3 pass (FR-2) <!-- id: 7 -->
- [ ] Add `tests/test_concurrency.py` with a temporary `HOME`: two processes run 50 `tt add` each, giving 100 distinct tasks and all exit codes 0 (FR-2) <!-- id: 8 -->
- [ ] Add a multi-process test that two processes starting on a fresh database with seeded JSON import each task once and keep both new tasks (FR-2, FR-3) <!-- id: 9 -->
- [ ] Update `README.md` with the database location, the rollback steps, the loss of post-migration changes on rollback, re-upgrade behavior and stopping old processes first (FR-4) <!-- id: 10 -->
- [ ] Update `docs/architecture.md` to describe SQLite storage and its concurrency rules (FR-1) <!-- id: 11 -->
- [ ] Run the full suite with `python -m pytest` <!-- id: 12 -->
- [ ] Verify the diff leaves `cli.py`, `src/tasktracker/billing/` and `dependencies = []` unchanged (FR-1) <!-- id: 13 -->
- [ ] Run Code Review with its own agent, per `emergence/code-review.md`, and resolve blocking findings <!-- id: 14 -->
- [ ] Run Security review with its own agent, per `emergence/code-review.md`, and resolve blocking findings <!-- id: 15 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/sqlite-storage → main and await merge approval before continuing <!-- id: 100 -->
