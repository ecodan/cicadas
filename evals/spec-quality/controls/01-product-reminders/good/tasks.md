---
summary: "One partition, feat/due-reminders: build and test the reminder formatter, wire up `tt remind --days`, update the README, pass the quality gates, then complete the initiative and open the final PR."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
  - "When checking the PR boundary."
depends_on:
  - "prd.md"
  - "approach.md"
modules:
  - "src/tasktracker/notifications.py"
  - "src/tasktracker/cli.py"
  - "tests"
  - "README.md"
index:
  partition_one: "## Partition: feat/due-reminders"
  initiative_boundary: "## Initiative Boundary"
next_section: "done"
---

# Tasks: Due-Date Reminders

## Partition: feat/due-reminders

- [ ] Add `reminder_summary(tasks, today, days)` to `notifications.py`, selecting open tasks due from today through today+days, inclusive; done when tasks that are done, undated or beyond the window are left out (FR-1.1) <!-- id: 1 -->
- [ ] In `reminder_summary`, put all open overdue tasks first, marked `OVERDUE`, and sort each group by due date then ID (FR-1.3) <!-- id: 2 -->
- [ ] In `reminder_summary`, return one line per task in the PRD format, or `no reminders` when none qualifies; send no email or push (FR-1.4) <!-- id: 3 -->
- [ ] Add `tests/test_notifications.py` with a fixed `today`, covering yesterday, today, day N, day N+1, an old overdue task with days 0, done and undated tasks, ordering and the empty result (FR-1.1, FR-1.3, FR-1.4) <!-- id: 4 -->
- [ ] Add the `remind` subcommand to `cli.py` with `--days` defaulting to 3, rejecting negative and non-integer values with exit code 2, using the UTC date and never saving the store (FR-1.2, FR-1.4) <!-- id: 5 -->
- [ ] Add `tests/test_cli_remind.py`, running the CLI in a subprocess with a temporary `HOME`: overdue then upcoming order, default and custom `--days`, invalid values, missing store and unchanged store (FR-1.1, FR-1.2, FR-1.3, FR-1.4) <!-- id: 6 -->
- [ ] Add `tt remind [--days N]` to the usage block in `README.md` (FR-1.2) <!-- id: 7 -->
- [ ] Run the full suite with `python -m pytest` and confirm it exits 0 <!-- id: 8 -->
- [ ] Run Code Review with a separate agent and resolve blocking findings <!-- id: 9 -->
- [ ] Run Security review with a separate agent and resolve blocking findings <!-- id: 10 -->
- [ ] Confirm the diff leaves `src/tasktracker/billing/` and `pyproject.toml` unchanged <!-- id: 11 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/due-date-reminders → master and await merge approval before continuing <!-- id: 100 -->
