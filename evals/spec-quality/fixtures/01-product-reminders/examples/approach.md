---
summary: "Deliver `tt remind` in one partition, feat/due-reminders: a pure formatting function in notifications.py, a `remind` subcommand in cli.py, tests and a README line. No storage, model or billing changes and no migration."
phase: "approach"
when_to_load:
  - "When starting the feature branch or reviewing its scope and acceptance criteria."
  - "When checking sequencing and risks."
depends_on:
  - "prd.md"
modules:
  - "src/tasktracker/notifications.py"
  - "src/tasktracker/cli.py"
  - "tests/test_reminders.py"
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

# Approach: Due-date reminders

## Strategy

The change is small and cohesive, so it ships as one partition. Add `reminders(tasks, today, days)` to `notifications.py`, returning the output string as `overdue_summary` does. `cli.py` parses `--days`, passes the UTC date and prints the result. No UX or tech design document was drafted; this approach rests on `prd.md` and the repository.

## Partitions (Feature Branches)

### Partition 1: Due-date reminders → `feat/due-reminders`
**Modules**: `src/tasktracker/notifications.py`, `src/tasktracker/cli.py`, `tests/test_reminders.py`, `README.md`
**Scope**: FR-1.1 through FR-1.7. Nothing under `billing/` may change.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- setup: `python -m pip install -e . pytest`
- test: `python -m pytest`
- No persistent process, so there is no start, ready-check or teardown.
- For each criterion, use a fresh store with `export HOME="$(mktemp -d)"` in a disposable shell, after setup.
- Relative dates: `day() { python -c "import sys; from datetime import datetime, timedelta, timezone; print(datetime.now(timezone.utc).date() + timedelta(days=int(sys.argv[1])))" "$1"; }`

#### Acceptance Criteria
- [ ] After `tt add Soon --due "$(day 1)"` then `tt add Late --due 2000-01-01`, `tt remind` exits 0 and prints exactly two lines: `OVERDUE   2 Late (med) due 2000-01-01`, then the line for `Soon`, without `OVERDUE`.
- [ ] With tasks due at `day 3` and `day 4`, `tt remind` prints only the first.
- [ ] With the same tasks, `tt remind --days 4` prints both.
- [ ] With tasks due at `day 0` and `day 1`, `tt remind --days 0` prints only the first, without `OVERDUE`.
- [ ] A task due `2000-01-01` is printed by `tt remind --days 0`.
- [ ] With two overdue and two upcoming tasks added out of date order, output lists the overdue pair then the upcoming pair, each by due date and then ID.
- [ ] Completed tasks (overdue or upcoming) and tasks with no due date are not printed.
- [ ] On an empty store, `tt remind` prints `no reminders` and exits 0.
- [ ] `tt remind --days -1` and `tt remind --days abc` exit 2 with a usage error on stderr.
- [ ] `tt remind --days 1000000000` exits 0.
- [ ] The task file is byte-identical before and after `tt remind`.
- [ ] The diff touches no file under `src/tasktracker/billing/`, adds no dependency and adds no email, push or network code.

#### Implementation Steps
1. Add `reminders()` to `notifications.py`. Select overdue tasks with `Task.is_overdue`. Select upcoming open tasks with `0 <= (due - today).days <= days`, which avoids date overflow.
2. Add the `remind` subparser to `cli.py` with a non-negative integer type for `--days`, default 3.
3. Add tests and the README usage line.

## Sequencing

There is one partition, so there are no cross-branch dependencies. Within it, formatting comes before CLI wiring, which calls it.

### Partitions DAG

```yaml partitions
- name: feat/due-reminders
  modules: [src/tasktracker/notifications.py, src/tasktracker/cli.py, tests/test_reminders.py, README.md]
  depends_on: []
```

## Migrations & Compat

No data format changes and no migration. Existing commands, including `tt overdue`, behave as before.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| `cli.py` also dispatches the protected billing command | Add only the `remind` parser and branch; leave the invoice code untouched |
| Date-dependent tests become flaky | Pass a fixed `today` in unit tests; use relative or long-past dates in CLI tests |
| CLI tests touch the real task file | Run them in a subprocess with `HOME` set to a temporary directory |

## Alternatives Considered

- **Extend `tt overdue`:** rejected because the request asks for `tt remind`, and changing `overdue` would alter existing behaviour.
- **Separate partitions for formatting and CLI:** rejected because neither delivers user value alone.
