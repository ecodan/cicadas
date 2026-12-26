---
summary: "The operator runs `cicadas.py report {initiative}` and opens `report.html`. The page answers in order: where is it, what needs attention, how it got here, which gates have proof, and where the documents are. Detail sits behind native expanders."
phase: "ux"
when_to_load:
  - "When building the report command output or page layout."
  - "When choosing labels or messages for gate and stage states."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/report.py"
  - "src/cicadas/SKILL.md"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Operator Goals and Constraints"
---

# Operator Experience: build-report

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** Know in one minute where a build stands and what still needs a person.

**Constraints:**
- Status first, details on demand.
- The page opens from disk, offline, with scripts disabled.
- Missing proof looks different from proof.

## Affected Surfaces

| Surface | Change | Compatibility Notes |
|---------|--------|---------------------|
| `cicadas.py report {initiative} [--output PATH]` | New command | None |
| `report.html` in the initiative folder | New generated file | Overwritten on each run; moves with the folder on archive |
| `SKILL.md` | Run the report at completion, link to it, keep the chat message short; document `skipped: reason` and the command | Small edits to existing text and added lines |
| `templates/tasks.md`, `tweaklet.md`, `buglet.md` | Say to give each gate its own task line | Existing task files are unaffected |
| `get-events` | No visible change | Existing arguments and output unchanged |

### Page layout

```
multi-harness-support   Initiative
Merged in PR #28 (link). Gates: 3 done, 3 open, 0 skipped, 5 no record. No other open tasks.
Generated 2026-12-26 10:00 UTC from commit e08502c. Nothing was pending.

NEEDS ATTENTION
  o open       Manual verification: "Manual verification on the maintainer's machine..."
  o open       Deep code review: no clear record for feat/harness-registry
  o open       Reflect: no clear record for feat/docs-release

FLOW
  ✓ Emergence > ✓ Kickoff > ✓ feat/harness-registry > ... > ✓ Merges > ✓ Review > ✓ Canon > ✓ Final PR

GATES
  ? no record  Tests              No clear record
  o open       Deep code review   review.md: PASS WITH NOTES, 3 of 4 partitions  [evidence]
  ✓ done       Canon synthesis    commit 1ac37e5 changed 3 canon documents
  ...all eleven, always in the same order

DOCUMENTS   requirements | technical brief | tech design | approach | tasks | decisions | review
> Records used (expander): each file as read, missing or malformed
```

- **Needs attention** lists open gates, then unchecked tasks that no gate already covers, first ten lines; the rest are in an expander. It is left out when empty.
- **Generated line** sits under the status. It says what could not be known yet, for example: `Not known yet: canon commit (archive not committed), final PR (not merged). Run the command again after the merge.` These items are not repeated under Needs attention.
- **Flow** is an ordered list that wraps on narrow screens. Each stage shows its state word and a one-line evidence note.
- **Evidence** is one line per gate. More than one record goes into a `details` expander.

## Operator Flows

### Flow 1: Finish an initiative

1. The agent synthesizes canon, archives, updates the index, then runs `report {initiative}`.
2. The command prints `Generated: .cicadas/archive/20261225-222448-multi-harness-support/report.html`.
3. The agent commits the page with the archive, opens the PR, and replies with the PR link, the page path and anything that needs attention. This copy lists the canon commit and final PR as not known yet.
4. After the PR merges, the agent runs `report {initiative} --output` with a path outside the repository. That page has the final state and the PR link, and nothing new to commit.

**Alternate path:** If the command fails, the agent says so and continues; the report never blocks completion.

### Flow 2: Check a build in progress

1. The operator runs `report {initiative}`.
2. The page shows the started partition as current and unstarted ones as not reached.

**Alternate path:** An unknown name exits 1 with `[ERR]  No draft, active or archived initiative named 'x'.`

### Flow 3: Record a skipped gate

1. The agent leaves the task unchecked and adds a reason at the end of the line: `- [ ] Security review — skipped: docs-only change`.
2. The page shows Security review as skipped, with that reason.

**Alternate path:** `skipped:` with no reason stays open.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Start** | `report {initiative}` | No prompt; runs once and exits |
| **Progress** | Not applicable | The run is short; no progress output |
| **Success** | Page written | `Generated: {path}`, exit 0 |
| **Warning** | Record missing or malformed | Named on the page under Records used; malformed ones also in Needs attention; exit 0 |
| **Error** | Unknown name, or page cannot be written | `[ERR]  ...` with the reason, exit 1 |

Page states:

| Symbol and word | Meaning |
|-----------------|---------|
| ✓ done | A named record proves it |
| ▶ current | Started or next, not finished (stages only) |
| · not reached | A later stage of a live build (stages only) |
| o open | Something is recorded, but it is incomplete, blocked or unchecked |
| – skipped | Someone recorded a reason for not doing it |
| ? no record | No record that clearly shows it either way |

## Copy and Message Guidelines

- Short, factual sentences. Quote the record; do not interpret it.
- Say `No clear record`, not "not done": the work may have happened without a clear record.
- Name the kind of evidence: `checked task`, `review.md verdict`, `event`, `commit`.
- The agent's completion message is at most a few lines: PR link, page path, open items.

## Accessibility and Readability

- **Terminal readability:** One plain output line; no color.
- **Screen reader / editor readability:** One `h1`, an `h2` per section, an ordered list for the flow, a real table with header cells for gates. Symbols are hidden from screen readers because the word is always present.
- **Color:** Never the only signal. Text contrast is at least 4.5:1 in light and dark mode, following the system setting.
- **Machine readability:** Not a goal; scripts should read the source records.
