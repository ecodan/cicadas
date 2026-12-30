---
summary: "Deliver CSV import in one partition, `feat/csv-import`: a new `csv_import.py` parser, an `import` subcommand in `cli.py` that appends through the existing Storage, tests and docs. No storage format, model or billing changes."
phase: "approach"
when_to_load:
  - "When starting the CSV import feature branch or reviewing its scope and acceptance criteria."
depends_on:
  - "prd.md"
modules:
  - "src/tasktracker/csv_import.py"
  - "src/tasktracker/cli.py"
  - "tests"
  - "docs"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "done"
---

# Approach: CSV Import

## Strategy

One sequential piece of work on one feature branch. The parser and the command are small and share one contract, so splitting them would leave an unused module after the first merge.

PR boundaries assume the default: no feature PR, and one PR when the initiative merges. No UX or tech design document was supplied for this draft, so the interface and design decisions are recorded here and in `prd.md`.

## Partitions (Feature Branches)

### Partition 1: CSV Import → `feat/csv-import`
**Modules**: `src/tasktracker/csv_import.py`, `src/tasktracker/cli.py`, `tests`, `README.md`, `docs/architecture.md`
**Scope**: Parsing, validation, the `import` subcommand, tests and documentation. Must not change `billing/`.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- setup: `python -m pip install -e . pytest`
- run: `HOME="$(mktemp -d)" tt import FILE.csv`, using a temporary HOME so real tasks are not touched
- test: `python -m pytest`

#### Acceptance Criteria

The acceptance file `five.csv` has these six lines:

```csv
title,due,prio,tags
Write report,2025-01-31,high,work;q1
Buy milk,,low,
Bad date,2025-13-01,med,
Call Sam,2025-02-02,,
File taxes,2025-04-15,high,home
```

- [ ] With an empty task file, `tt import five.csv` exits 0, prints `imported 4 task(s), skipped 1 row(s)` to stdout and `line 4: skipped: bad date '2025-13-01'` to stderr, and stores ids 1, 2, 3, 4
- [ ] With existing ids 2 and 7, the same import keeps both tasks' field values and adds ids 8, 9, 10, 11
- [ ] A row with priority `urgent` is skipped and reported as `bad priority 'urgent'`; a row with a bad date and bad priority produces one line naming both
- [ ] A row with an empty title is reported as `missing title`
- [ ] Extra columns, including `id`, `done` and `owner`, do not affect the stored tasks
- [ ] Headers such as ` Title ,DUE` in any order, with a UTF-8 byte order mark, import correctly
- [ ] A file with only a `title` column imports tasks with no due date, priority `med` and no tags
- [ ] Tags cell ` work ; ;q1 ` is stored as `work` and `q1`
- [ ] A blank line and a `,,,` row are not reported, and a later bad row keeps its physical line number
- [ ] A bad row containing a quoted multiline cell is reported at its starting line
- [ ] A missing file, invalid UTF-8, malformed CSV, an empty file, a missing `title` column or a repeated `title` column each exit 1, print `error:` to stderr and leave the task file byte-identical
- [ ] A file whose rows are all bad exits 0, reports each row and leaves the task file unwritten
- [ ] A 10,000 row import finishes in under 2 seconds

#### Implementation Steps
1. Add `csv_import.py` with a function that takes a path and the first free id, and returns the new tasks and the row errors. It raises one dedicated exception for file-level failures.
2. Open with `encoding="utf-8-sig"` and `newline=""`. Use `csv.reader` in strict mode. Take each row's starting line as the previous `line_num` plus 1.
3. Add the `import` subcommand in `cli.py`. Load tasks, pass `store.next_id(tasks)`, append the results and save once, only if there is at least one new task.
4. Add tests and update the docs.

## Sequencing

There is one partition, so there are no cross-partition dependencies. Within it, build the parser, then the command, then the docs.

### Partitions DAG

```yaml partitions
- name: feat/csv-import
  modules: [src/tasktracker/csv_import.py, src/tasktracker/cli.py, tests, README.md, docs/architecture.md]
  depends_on: []
```

## Migrations & Compat

No migration is needed. The JSON format and `Task` already support `tags`, and existing commands keep their behavior.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Tests write to the real `~/.tasktracker/tasks.json` | The default path is bound at import time, so run CLI tests as subprocesses with a temporary HOME, or replace `Storage` in `cli` |
| Line numbers drift with blank lines or multiline cells | Derive them from the reader's `line_num` and test both cases |
| A late parse error leaves a partial import | Parse the whole file before saving |

## Alternatives Considered

- **`csv.DictReader`**: it skips blank lines and hides repeated headers, which makes line numbers and header checks harder.
- **Parsing inside `cli.py`**: harder to test apart from argument handling.
- **A spreadsheet library**: unnecessary for CSV and would add a dependency.
