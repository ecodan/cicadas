---
summary: "approach"
phase: "x"
when_to_load:
  - "when"
depends_on:
  - "none"
modules:
  - "src/a.py"
index:
  a: "## A"
next_section: "done"
---

# Approach

## Strategy

Do it in order.

## Partitions (Feature Branches)

### Partition 1: Reminders → `feat/reminders`
**Modules**: `src/tasktracker/cli.py`, `src/tasktracker/notifications.py`
**Scope**: stuff.

### Partition 2: Docs → `feat/docs`
**Modules**: `docs/architecture.md`
**Scope**: stuff.

### Partition 3: Extra → `feat/extra`
**Modules**: `src/tasktracker/models.py`
**Scope**: stuff.

## Sequencing

Linear.

## Risks & Mitigations

None.
