---
summary: "A maintainer asks their agent to follow tools/tuner/TUNER.md. The agent asks for projects and level, runs collect, reviews, searches, optionally trials after a confirmed run count, and submits one findings file; refusals name the offending text."
phase: "ux"
when_to_load:
  - "When changing tuner commands, questions, output or refusals."
depends_on:
  - "technical-brief.md"
modules:
  - "tools/tuner"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Operator Goals and Constraints"
---

# Operator Experience: tuning-skill

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** run a review when wanted and trust that the findings file is safe to keep in the Cicadas checkout.

**Constraints:** works from any harness; scripts need only Python and git (`gh` optional); no change to any reviewed project.

## Affected Surfaces

| Surface | Content |
|---------|---------|
| `tools/tuner/TUNER.md` | The runbook the maintainer points an agent at |
| `tune.py collect` | Facts and a short table |
| `tune.py check-query` | Refuses an unsafe search query |
| `tune.py trial prepare\|plan\|run` | Version copies, run count, comparison with spread |
| `tune.py submit` | Checks and files the findings |

## Operator Flows

1. Maintainer: "Run the tuner on PATH." The agent asks which record level (default 1; level 3 also asks which transcripts folder).
2. `collect` prints the counts; the agent reads them and the records at that level.
3. The agent checks each query with `check-query`, then searches.
4. The agent drafts a report and findings, then runs `submit`.
5. Only if the maintainer asks for a trial: `trial prepare`, edit the lean copy, `trial plan`, show the run count, wait for yes, `trial run`, add the result to the findings and `submit`.

## States and Feedback

| State | Feedback |
|-------|----------|
| Level 3 without a folder | `[ERR]` level 3 needs `--transcripts` |
| Unreadable record | Listed under "not read", run continues |
| Run count missing or wrong | `[ERR]` with the required number; nothing starts |
| Identical or unread change in a trial | `[ERR]` names the files; nothing starts |
| Unsafe text | `[ERR]` lists each hit and where; nothing written |
| Filed | `[OK]` path of the file, and any possible duplicates |
| No Cicadas checkout | `[OK]` local path, "carry this to your Cicadas checkout's .cicadas/inbox/" |

## Copy and Message Guidelines

Words are called words, never tokens. Thin evidence says "too few runs". Every trial result says it compared documents, not built code.

## Accessibility and Readability

Plain text and Markdown; no colour carries meaning.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: Report instead of filing
- Date and stage: 2026-12-26, on initiative/tuning-skill at e793799
- Now: No check-query, submit or refusals. The agent writes a short report in the temp folder that collect prints and tells the maintainer its path.
- Why: The maintainer asked for it: reports are throwaway and never go into the repo, so a privacy filter has no job.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: adds
- Replaces: none
<!-- amendments:end -->
