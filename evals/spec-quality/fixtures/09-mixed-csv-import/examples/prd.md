---
summary: "Add `tt import FILE.csv` so users can bring tasks over from a spreadsheet. It reads title, due, prio and tags, ignores other columns, skips and reports bad rows by line number, and only appends, with ids continuing from the current maximum."
phase: "clarify"
when_to_load:
  - "When defining or reviewing CSV import goals, scope, requirements and risks."
  - "When validating that the implementation matches the intended import behavior."
depends_on: []
modules:
  - "src/tasktracker/cli.py"
  - "src/tasktracker/csv_import.py"
index:
  executive_summary: "## Executive Summary"
  success_criteria: "## Success Criteria"
  user_journeys: "## User Journeys"
  scope: "## Scope"
  functional_requirements: "## Functional Requirements"
  non_functional_requirements: "## Non-Functional Requirements"
  open_questions: "## Open Questions"
  risk_mitigation: "## Risk Mitigation"
next_section: "done"
---

# PRD: CSV Import

## Executive Summary

People who keep their task list in a spreadsheet must currently retype each task with `tt add` to use `tt`. `tt import FILE.csv` brings those tasks over in one command, reports the rows it could not read, and leaves existing tasks as they are.

### What Makes This Special

- **Partial success** — one bad row does not block the good ones.
- **Actionable errors** — each skipped row is reported by its line number in the file.
- **Append-only** — an import never overwrites an existing task.

## Success Criteria

### User Success

1. **Bulk entry** — a 5 row file with 1 bad row imports 4 tasks and reports the bad line.
2. **Fixable errors** — each skipped row is reported with its line number and the reason.
3. **Safe to run** — every task that existed before the import has the same field values afterwards.

### Technical Success

1. Automated tests cover every functional requirement and pass.
2. No runtime dependency is added, and nothing under `billing/` changes.

### Measurable Outcomes

- The 5 row acceptance file yields exactly 4 new tasks and exactly 1 reported line.
- Imported ids run consecutively from the previous maximum id plus 1.

## User Journeys

### Journey 1: Spreadsheet User — Moving In

A single user has been tracking work in a spreadsheet and wants to switch to `tt`, but retyping every row is tedious. They export the sheet as CSV, including columns of their own such as notes, and run `tt import`. Most rows arrive at once, and one with a mistyped date is named by line number. They fix that row, put it in a file with the header, and import it, so the other rows are not duplicated.

**Requirements Revealed:** CSV reading, column selection, row validation, line-numbered reporting, partial import.

### Journey 2: Existing User — Adding a Batch

A user who already has tasks in `tt` receives a list of new work as a spreadsheet. They need to add it without risking what they already track, including completed tasks. After the import, old tasks are unchanged and new ones follow on from the highest id.

**Requirements Revealed:** append-only import, id continuation, safe failure on unreadable files.

### Journey Requirements Summary

| User Type | Key Requirements |
|-----------|-----------------|
| **Spreadsheet User** | CSV reading, validation, line-numbered errors, partial import |
| **Existing User** | append-only writes, id continuation, safe failure |

## Scope

### MVP — Minimum Viable Product (v1)

**Core Deliverables:**
- The `tt import FILE.csv` command.
- Row validation with line-numbered reports and an import summary.
- Tests, plus README and architecture updates.

**Quality Gates:**
- The 5 row acceptance test passes.
- The full test suite passes.

### Growth Features (Post-MVP)

**v2: Convenience**
- Dry run, duplicate detection, other delimiters and date formats.

### Vision (Future)

- CSV export.

Out of scope for v1: the v2 and Vision items, updating existing tasks from a file, importing `id`, `done` or `owner`, file locking, and any change to billing.

## Functional Requirements

### 1. Reading the File

**FR-1.1:** `tt import FILE.csv` reads tasks from a comma-separated file with a header row, using the columns `title`, `due`, `prio` and `tags`.
- Header names match regardless of case and surrounding spaces. Columns may be in any order.
- The file is read as UTF-8, with or without a byte order mark.
- Cell values are trimmed of surrounding spaces.
- `tags` holds several tags separated by `;`. Each is trimmed and empty ones are dropped.
- Only `title` is a required column. An absent or empty `due` means no due date, `prio` means `med`, and `tags` means no tags.

**FR-1.2:** Unknown columns are ignored, including `id`, `done` and `owner`.
- Imported tasks are not done and have the default owner.

**FR-1.3:** A file that cannot be used as a whole imports nothing.
- This covers a missing or unreadable file, invalid UTF-8, malformed CSV, no header row, no `title` column, and a repeated recognized column.
- The command prints a message starting `error:` to stderr, exits 1, and leaves the task file unchanged.

### 2. Validating Rows

**FR-2.1:** A row with a bad date or a bad priority is skipped, and the good rows are imported.
- A date is good if `tt add --due` would accept it (`date.fromisoformat`).
- A priority is good if it is exactly `low`, `med` or `high`, or empty.

**FR-2.2:** A row with an empty `title` is skipped.

**FR-2.3:** Each skipped row is reported once on stderr with its line number and every reason it failed.
- Format: `line 4: skipped: bad date '2025-13-01'`. Other reasons are `bad priority 'urgent'` and `missing title`, joined by `; `.
- The line number is the physical line where the row starts. The header is line 1.

**FR-2.4:** Rows whose cells are all empty, and blank lines, are ignored without a report. They still count toward line numbers.

### 3. Writing Tasks

**FR-3.1:** An import never overwrites, changes or removes an existing task.

**FR-3.2:** Imported ids continue from the current maximum id, consecutively and in file order.
- Skipped rows use no id.

**FR-3.3:** A completed import prints `imported N task(s), skipped M row(s)` to stdout, with the actual counts, and exits 0, even if rows were skipped.

## Non-Functional Requirements

- **Performance:** A 10,000 row file imports in under 2 seconds on a developer machine.
- **Reliability:** The whole file is parsed before the task file is written, and it is written at most once. If no row is good, it is not written.
- **Security:** Cell contents are treated only as data and are never evaluated or executed.
- **Maintainability:** Parsing lives in its own module, separate from argument handling, with no new runtime dependencies.

## Open Questions

The source request does not settle these. The draft makes the choice shown, and the product owner should confirm each before kickoff.

- Tags are separated by `;`.
- Priority is case-sensitive, as in `tt add`, so `High` is rejected.
- Rows with an empty title are skipped, although the request names only bad dates and priorities.
- Skipped rows do not make the exit code non-zero.
- Importing the same file twice creates duplicate tasks.

## Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Spreadsheet dates use a local format such as 31/01/2025 | High | Med | Report each line and value; document the expected format |
| Capitalized priorities cause many skipped rows | Med | Med | Report the value; document allowed values |
| A user re-imports a corrected full file and gets duplicates | Med | Med | Document that import always appends |
| The existing non-atomic save is interrupted and damages the task file | Low | High | Write once per import; atomic storage is outside this scope |
| Adoption is low because the columns are not discoverable | Low | Low | Document columns in README and command help |
| Scope grows into a general importer | Low | Med | Hold v1 to the four columns |
