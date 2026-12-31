---
summary: "Implement `tt remind` on feat/due-reminders: formatting, CLI wiring, tests and README, then verification and review, followed by canon, archive and the initiative PR."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
  - "When checking PR boundaries."
depends_on:
  - "prd.md"
  - "approach.md"
modules:
  - "src/tasktracker/notifications.py"
  - "src/tasktracker/cli.py"
  - "tests/test_reminders.py"
  - "README.md"
index:
  partition_one: "## Partition: feat/due-reminders"
  initiative_boundary: "## Initiative Boundary"
next_section: "done"
---

# Tasks: Due-date reminders

## Partition: feat/due-reminders

- [ ] Add `reminders(tasks, today, days)` to `notifications.py` that selects open dated tasks from today through today plus `days`, inclusive (FR-1.1, FR-1.4). Done when it returns the qualifying tasks for a fixed `today`. <!-- id: 1 -->
- [ ] Put all overdue tasks first with the `OVERDUE ` prefix, and order each group by due date then ID (FR-1.3). Done when mixed input returns in that order. <!-- id: 2 -->
- [ ] Format lines as `ID TITLE (PRIO) due YYYY-MM-DD` and return `no reminders` when nothing qualifies (FR-1.5, FR-1.6). Done when output matches these strings exactly. <!-- id: 3 -->
- [ ] Add the `remind` subcommand with help text to `cli.py`, using the UTC date and printing the `notifications.py` result, with no email or push (FR-1.1, FR-1.7). Done when `tt remind` runs and leaves the task file unchanged. <!-- id: 4 -->
- [ ] Add `--days N`, default 3, accepting non-negative integers and rejecting others with exit code 2 (FR-1.2). Done when `0` and `4` work and `-1` and `abc` are rejected. <!-- id: 5 -->
- [ ] Add unit tests in `tests/test_reminders.py` for yesterday, today, N, N+1, very large N, ordering, ties, completed, undated and empty input (FR-1.1, FR-1.3, FR-1.4, FR-1.6). Done when they pass. <!-- id: 6 -->
- [ ] Add CLI tests in a subprocess with a temporary `HOME` for the one-overdue-one-upcoming scenario, `--days`, invalid values and an unchanged task file (FR-1.2, FR-1.3, FR-1.5). Done when they pass. <!-- id: 7 -->
- [ ] Add `tt remind [--days N]` to the README usage block. Done when the line is present. <!-- id: 8 -->
- [ ] Run the full suite with `python -m pytest`. Done when all tests pass. <!-- id: 9 -->
- [ ] Run the acceptance criteria in `approach.md`. Done when every criterion passes. <!-- id: 10 -->
- [ ] Run Code Review with its own agent per `emergence/code-review.md`. Done when blocking findings are resolved. <!-- id: 11 -->
- [ ] Run Security review with its own agent per `emergence/code-review.md`, confirming no `billing/` changes. Done when blocking findings are resolved. <!-- id: 12 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, archive --type initiative, update-index, commit) before opening the PR <!-- id: complete-initiative -->
- [ ] Open PR: initiative/due-date-reminders → master and await merge approval before continuing <!-- id: PR-initiative -->
