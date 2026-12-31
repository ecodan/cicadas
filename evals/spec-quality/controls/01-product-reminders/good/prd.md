---
summary: "Users of the tasktracker CLI forget deadlines. A new `tt remind` command prints overdue tasks first, marked OVERDUE, followed by tasks due within the next N days (default 3, set with --days). Output is console only, through notifications.py, with no email or push."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the scope and behavior of due-date reminders."
  - "When validating that the implementation of `tt remind` matches the request."
depends_on: []
modules:
  - "src/tasktracker/notifications.py"
  - "src/tasktracker/cli.py"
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

# PRD: Due-Date Reminders

## Executive Summary

People who track tasks with `tt` forget deadlines. `tt list` mixes all tasks together, and `tt overdue` reports only a count, so neither shows what is late and what is about to be. `tt remind` prints both in one view, with the late tasks first.

### What Makes This Special

- **One command:** Late and upcoming work appear together.
- **Urgency first:** Overdue tasks lead the output and are marked `OVERDUE`.
- **Nothing to set up:** It reads the existing task store and prints to the console.

## Success Criteria

### User Success

1. **See what is late:** `tt remind` prints every open overdue task, marked `OVERDUE`, before any other task.
2. **See what is coming:** `tt remind` prints every open task due within the chosen window.

### Technical Success

1. On a store with one overdue task and one upcoming task, `tt remind` prints both, the overdue one first.
2. The existing tests and the new tests pass.

### Measurable Outcomes

- Every functional requirement below is covered by at least one passing automated test.
- The project's runtime dependency list stays empty.

## User Journeys

### Journey 1: Sam, a solo task tracker user (illustrative): Catching a deadline

Sam records tasks with due dates using `tt add` but rarely reads the full list, so deadlines slip by. Sam learns of `tt remind` from the README and runs it at the start of the day. The late report appears at the top, marked `OVERDUE`, with the work due in the next three days below it. Before a busy week, Sam runs `tt remind --days 7` to look further ahead.

**Requirements Revealed:** overdue marking, urgency ordering, upcoming window, adjustable window, console output.

### Journey Requirements Summary

| User Type | Key Requirements |
|-----------|-----------------|
| **Solo CLI user** | overdue marking, urgency ordering, adjustable upcoming window, console output |

## Scope

### MVP: Minimum Viable Product (v1)

**Core Deliverables:**
- The `tt remind` command with the `--days N` option.
- Reminder formatting in `notifications.py`.
- A README usage line.

**Quality Gates:**
- The full test suite passes.
- No change under `src/tasktracker/billing/`, which is a protected path.

### Out of Scope

- Email and push notifications.
- Scheduled or background reminders.
- Changes to the task model, the storage format or the existing commands.
- Filtering by owner or priority.

### Vision (Future)

- No follow-on work is requested.

## Functional Requirements

### 1. Reminders

**FR-1.1:** `tt remind` prints open (not done) tasks that are due from today through N days from today, inclusive.
- N defaults to 3.
- A task due today is upcoming, not overdue.
- Tasks with no due date, done tasks and tasks due more than N days ahead are not printed.

**FR-1.2:** `--days N` sets the window.
- `--days 0` shows overdue tasks and tasks due today.
- A negative or non-integer N prints a usage error and exits with code 2.

**FR-1.3:** Every open task due before today is printed before any upcoming task and is marked `OVERDUE`.
- Overdue tasks are printed however old they are and whatever the value of N.
- Within each group, tasks are ordered by due date, earliest first, then by ID.

**FR-1.4:** Reminders are console output produced through `notifications.py`. No email or push is sent.
- Each task takes one line. Overdue: `OVERDUE ID TITLE (due YYYY-MM-DD)`. Upcoming: `ID TITLE (due YYYY-MM-DD)`.
- When no task qualifies, the command prints `no reminders`.
- The command exits with code 0 in both cases.

## Non-Functional Requirements

- **Performance:** One pass to select tasks and one sort per group, over the single local store.
- **Reliability:** `tt remind` does not modify the task store. A missing store prints `no reminders`.
- **Security:** No network access and no new input source beyond the `--days` integer.
- **Maintainability:** No new dependencies. Selection and formatting take `today` as an argument so tests do not depend on the clock.

## Open Questions

None of these blocks implementation. Each records an assumption the request did not settle, for the reviewer to confirm.

- "Today" is the UTC date, matching `tt overdue`. Users far from UTC may see a date boundary shift.
- The line format, the `no reminders` message and the rejection of negative N are chosen defaults.
- Reminders include tasks from all owners, as `tt list` does.

## Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Off-by-one errors at the window edges | Med | Med | Test yesterday, today, day N and day N+1 |
| UTC date differs from the user's local date | Med | Low | Follow the existing convention and list it for review |
| Users expect reminders without running a command | Low | Low | README describes `tt remind` as an on-demand command |
