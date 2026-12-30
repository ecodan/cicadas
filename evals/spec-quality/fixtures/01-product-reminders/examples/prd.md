---
summary: "Add `tt remind` to tasktracker so users see missed and approaching deadlines. It prints overdue tasks first, marked OVERDUE, then tasks due within the next N days (default 3, `--days N`), using console output only."
phase: "clarify"
when_to_load:
  - "When defining or reviewing reminder goals, scope, success criteria and risks."
  - "When validating that the implementation of `tt remind` matches the intended behaviour."
depends_on: []
modules:
  - "src/tasktracker/cli.py"
  - "src/tasktracker/notifications.py"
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

# PRD: Due-date reminders

## Executive Summary

tasktracker users forget deadlines. `tt list` mixes all tasks together, and `tt overdue` prints only a count, so neither says which tasks need attention now. `tt remind` prints the overdue tasks and those coming due soon.

### What Makes This Special

- **One command** answers "what needs attention?"
- **Overdue first**, so missed deadlines are seen before upcoming ones.
- **Local only**, with no accounts, email, push or new dependencies.

## Success Criteria

### User Success

1. On a store with one overdue and one upcoming task, `tt remind` prints both, the overdue one first.
2. Every overdue line is marked `OVERDUE`.
3. `tt remind --days N` changes how far ahead the command looks.

### Technical Success

1. Automated tests cover ordering, the window boundaries, exclusions and the CLI option, and the full suite passes.
2. `pyproject.toml` gains no dependencies.

### Measurable Outcomes

- The two-task scenario above produces exactly two lines in the required order.
- A task due in N days is printed and a task due in N+1 days is not.

## User Journeys

### Journey 1: Sam, a solo user — catching up in the morning

Sam tracks their own work with `tt` and has missed a deadline because it was buried in the full list. They find `tt remind` in the README or `tt --help` and run it at the start of the day. The missed task appears at the top marked `OVERDUE`, followed by what is due in the next few days. Before planning a week, Sam runs `tt remind --days 7`. Success is no longer being surprised by a deadline.

**Requirements Revealed:** reminder command, overdue marking, ordering, adjustable window.

### Journey Requirements Summary

| User Type | Key Requirements |
|-----------|-----------------|
| **Solo user** | reminder command, overdue marking, ordering, adjustable window |

## Scope

### MVP — Minimum Viable Product (v1)

**Core Deliverables:**
- `tt remind` with `--days N`
- Reminder formatting in `notifications.py`
- Tests and a README usage line

**Quality Gates:**
- The full test suite passes.
- Nothing under `billing/` changes.

### Growth Features (Post-MVP)

None are requested.

### Vision (Future)

Email and push delivery are out of scope. No future delivery channel is planned here.

## Functional Requirements

### 1. Reminders

**FR-1.1:** `tt remind` prints the tasks due within the next N days.
- N defaults to 3.
- "Within the next N days" means a due date from today through today plus N, both inclusive.

**FR-1.2:** `--days N` sets the window.
- `--days 0` shows overdue tasks and tasks due today.
- A negative or non-integer value is rejected with a usage error and exit code 2.

**FR-1.3:** Overdue tasks are listed first and marked `OVERDUE`.
- Overdue means an open task with a due date before today, as in `Task.is_overdue`.
- All overdue tasks are shown, whatever the value of N.
- Within each group, tasks are ordered by due date, earliest first, then by ID.

**FR-1.4:** Completed tasks and tasks without a due date are not printed.

**FR-1.5:** Each task is one line: `ID TITLE (PRIO) due YYYY-MM-DD`, with the ID right-aligned to width 3.
- Overdue lines are prefixed with `OVERDUE ` (including one space).

**FR-1.6:** When no task qualifies, the command prints `no reminders` and exits 0.

**FR-1.7:** Reminders use console output through `notifications.py`. There is no email or push.

## Non-Functional Requirements

- **Performance:** One load of the task file and one sort; no network calls.
- **Reliability:** `tt remind` does not modify the task file. Very large `--days` values do not crash it.
- **Security:** No new external input beyond the validated `--days` integer. No data leaves the machine.
- **Maintainability:** Selection and formatting take `today` as an argument so tests are deterministic. The behaviour of `tt overdue` is unchanged.

## Open Questions

These do not block drafting. Each has a default, chosen without Builder input, for the Builder to confirm or change at review.

- **Which date is "today"?** Default: the UTC date, matching `tt overdue`. Users far from UTC may see a one-day shift near midnight.
- **Whose tasks?** Default: all tasks in the store, since tasktracker is single user.
- **Other defaults:** the inclusive window, rejection of negative values, tie ordering, line format and `no reminders` text above are not specified in the request.

## Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Technical: off-by-one at the window edges | Med | Med | Tests for yesterday, today, N and N+1 |
| Technical: UTC date differs from the local date | Med | Low | Match existing behaviour and record it as an open question |
| Adoption: users do not discover or run the command | Med | Med | Add it to `--help` and the README |
| Resource: scope grows into delivery channels | Low | Med | Email and push are explicitly out of scope |
