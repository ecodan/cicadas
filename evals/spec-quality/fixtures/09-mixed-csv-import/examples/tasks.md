---
summary: "Implement CSV import on `feat/csv-import`: parser, then command, tests, docs and review gates, followed by canon, archive and the initiative PR."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
depends_on:
  - "prd.md"
  - "approach.md"
modules:
  - "src/tasktracker/csv_import.py"
  - "src/tasktracker/cli.py"
  - "tests"
index:
  partition_one: "## Partition: feat/csv-import"
  initiative_boundary: "## Initiative Boundary"
next_section: "done"
---

# Tasks: CSV Import

## Partition: feat/csv-import

- [ ] Create `src/tasktracker/csv_import.py` to read `title`, `due`, `prio` and `tags` with the header, encoding, trimming, default and `;` tag rules; tests cover each rule (FR-1.1) <!-- id: 1 -->
- [ ] Ignore unknown columns, including `id`, `done` and `owner`; a test shows imported tasks are not done and have the default owner (FR-1.2) <!-- id: 2 -->
- [ ] Raise a file-level error for missing or unreadable files, invalid UTF-8, malformed CSV, no header, no `title` column or a repeated recognized column; tests cover each (FR-1.3) <!-- id: 3 -->
- [ ] Skip rows with a bad date or priority while keeping good rows; tests cover both (FR-2.1) <!-- id: 4 -->
- [ ] Skip rows with an empty title; a test covers it (FR-2.2) <!-- id: 5 -->
- [ ] Return one error per skipped row with its starting line number and all reasons; tests include a multiline cell and a row with two faults (FR-2.3) <!-- id: 6 -->
- [ ] Ignore blank lines and all-empty rows without shifting later line numbers; a test covers it (FR-2.4) <!-- id: 7 -->
- [ ] Add the `import` subcommand with help text to `cli.py`, appending to existing tasks and saving once, only when there are new tasks; a test shows existing tasks keep their field values (FR-3.1) <!-- id: 8 -->
- [ ] Assign consecutive ids from `store.next_id(tasks)` in file order, using none for skipped rows; a test starts with ids 2 and 7 (FR-3.2) <!-- id: 9 -->
- [ ] Print the row errors to stderr and the summary to stdout with exit 0; print `error:` and exit 1 on file-level errors, leaving the task file byte-identical (FR-3.3, FR-1.3, FR-2.3) <!-- id: 10 -->
- [ ] Add the end-to-end test using the 5 row file from `approach.md`, with a temporary HOME, asserting 4 tasks and the line 4 report (FR-2.1, FR-3.3) <!-- id: 11 -->
- [ ] Time a 10,000 row import with a temporary HOME and confirm it takes under 2 seconds <!-- id: 12 -->
- [ ] Document `tt import` in `README.md`: columns, date format, priority values, tag separator and append-only behavior <!-- id: 13 -->
- [ ] Add `csv_import.py` to `docs/architecture.md` <!-- id: 14 -->
- [ ] Run the full suite with `python -m pytest` and confirm it passes <!-- id: 15 -->
- [ ] Run Code Review in its own agent and resolve blocking findings <!-- id: 16 -->
- [ ] Run Security review in its own agent and resolve blocking findings <!-- id: 17 -->
- [ ] Confirm the diff adds no runtime dependency and changes nothing under `src/tasktracker/billing/` <!-- id: 18 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/csv-import -> main and await merge approval before continuing <!-- id: 100 -->
