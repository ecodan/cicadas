---
summary: "A single partition, feat/due-reminders, adds a pure reminder formatter to notifications.py, wires a `remind` subcommand with --days into cli.py, adds tests and updates the README. There are no storage, model or billing changes."
phase: "approach"
when_to_load:
  - "When starting the feature branch or reviewing its scope and acceptance criteria."
  - "When checking the design decisions behind `tt remind`."
depends_on:
  - "prd.md"
modules:
  - "src/tasktracker/notifications.py"
  - "src/tasktracker/cli.py"
  - "tests"
  - "README.md"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "done"
---

# Approach: Due-Date Reminders

## Strategy

Deliver the feature in one sequential pass on one branch. The change is small and its parts depend on each other.

- Add `reminder_summary(tasks, today, days)` to `notifications.py`. It returns a string, as `overdue_summary` does.
- Select overdue tasks with `Task.is_overdue(today)`.
- Select upcoming tasks that are not done, have a due date and satisfy `0 <= (due - today).days <= days`. Subtracting dates avoids overflow for a very large N.
- Sort each group by `(due, id)` and print the overdue group first.
- In `cli.py`, add the `remind` subcommand with `--days`, default 3, using an argparse type that rejects negative values. Pass the UTC date, as `overdue` does.

## Partitions (Feature Branches)

### Partition 1: Due reminders → `feat/due-reminders`
**Modules**: `src/tasktracker/notifications.py`, `src/tasktracker/cli.py`, `tests`, `README.md`
**Scope**: FR-1.1 to FR-1.4. Nothing under `src/tasktracker/billing/` may change.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: not applicable, there is no persistent process. Invoke with `tt remind` after `pip install -e .`
- ready-check: not applicable, no server is started
- teardown: not applicable

#### Acceptance Criteria
Run each CLI check with `HOME` set to a new temporary directory, so the real task store is untouched. "Today" is the UTC date.

- [ ] With one task due yesterday and one due tomorrow, added upcoming first, `tt remind` exits 0 and prints exactly two lines: the overdue task starting with `OVERDUE`, then the upcoming task without it.
- [ ] With tasks due today, today+3 and today+4, `tt remind` prints the first two and not the third.
- [ ] With a task due today+4, `tt remind --days 4` prints it.
- [ ] `tt remind --days 0` prints tasks due today and overdue tasks, and not a task due tomorrow.
- [ ] A task due 100 days ago is printed with `OVERDUE` under `tt remind --days 0`.
- [ ] Done tasks and tasks with no due date are not printed.
- [ ] Within each group, lines are ordered by due date, then ID.
- [ ] With no store file, `tt remind` prints `no reminders`, exits 0 and creates no store file.
- [ ] `tt remind --days -1` and `tt remind --days abc` exit 2 with a usage error on stderr.
- [ ] The store file is byte-identical before and after `tt remind`.
- [ ] `python -m pytest` exits 0.
- [ ] `pyproject.toml` and `src/tasktracker/billing/` are unchanged.

#### Implementation Steps
1. Add `reminder_summary` and its unit tests.
2. Add the `remind` subcommand and its CLI tests.
3. Add `tt remind [--days N]` to the README usage block.

## Sequencing

There is one partition, so there is no ordering between branches and no dependency.

### Partitions DAG

```yaml partitions
- name: feat/due-reminders
  modules: [src/tasktracker/notifications.py, src/tasktracker/cli.py, tests, README.md]
  depends_on: []
```

## Migrations & Compat

No migration is needed. The storage format and the `Task` model are unchanged, and existing commands behave as before.

## Risks & Mitigations
| Risk | Mitigation |
|------|------------|
| CLI tests write to the real store, because `Storage` binds its default path at import | Run CLI tests in a subprocess with `HOME` set to a temporary directory |
| Date-dependent tests become flaky | Pass a fixed `today` in unit tests; build CLI test dates from the UTC date and avoid running assertions across a cached earlier date |
| Window edges are wrong by one day | Test yesterday, today, day N and day N+1 |

## Alternatives Considered

- **Extend `tt overdue`:** The request names a new `remind` command, and changing `overdue` would alter existing behavior.
- **Format in `cli.py`:** The request says to use `notifications.py`.
- **Scheduled reminders:** They are not requested and would add a background process.
