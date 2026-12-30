---
summary: "One partition, four tasks, one per requirement."
phase: "tasks"
when_to_load:
  - "When selecting the next storage task."
depends_on:
  - "technical-brief.md"
  - "approach.md"
modules:
  - "tt storage layer"
index:
  partition_one: "## Partition: feat/sqlite-storage"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/sqlite-storage"
---

# Tasks: Move task storage to SQLite

## Partition: feat/sqlite-storage

- [ ] Build the SQLite store behind Storage with sqlite3 and next_id (FR-1) <!-- id: 1 -->
- [ ] Import existing JSON data on first run (FR-2) <!-- id: 2 -->
- [ ] Leave the JSON file untouched for one release and test it (FR-3) <!-- id: 3 -->
- [ ] Test two concurrent tt add processes lose no tasks (FR-4) <!-- id: 4 -->
- [ ] Run the full suite and record the result

## Initiative Boundary

- [ ] Open PR: initiative/spec-quality-smoke -> master and await merge approval before continuing <!-- id: 5 -->
