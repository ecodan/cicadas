---
summary: "Commands, messages and report wording for amending specs, checking them and seeing what changed."
phase: "ux"
when_to_load:
  - "When changing the amend, record, report or open-pr output."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/emergence"
  - "src/cicadas/companions/cicadas-pr-prep"
  - "tests"
index:
  operator_goals_and_constraints: "## Operator Goals and Constraints"
  affected_surfaces: "## Affected Surfaces"
  operator_flows: "## Operator Flows"
  states_and_feedback: "## States and Feedback"
next_section: "Operator Goals and Constraints"
---

# Operator Experience: spec-amendments

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback

## Operator Goals and Constraints

A builder records a change in one command. A reader sees in one place how the result differs from the request. Everything works without a human, with any agent and any model.

## Affected Surfaces

<!-- amended: A1 -->
| Surface | Input | Output | Failure |
|---|---|---|---|
| `cicadas kickoff` | unchanged | also writes `original/` | a copy that fails stops kickoff before anything is registered |
| `cicadas amend NAME --doc D ...` | the text to change and the entry fields | `[OK]   prd.md: A1 recorded` | `[ERR]` and the reason, exit 1, nothing written |
| `cicadas amend NAME --check [--json]` | none | `[OK]` or one line per problem | exit 1 when a problem is found |
| `cicadas record review --kind requirements --changes F` | JSON file | `Recorded review` | `[ERR]` naming the bad field, exit 1 |
| `cicadas report NAME` | none | the page with the new section | malformed entries are listed under "Records used" |
| `cicadas report NAME --changes` | none | Markdown on standard output, no file | unknown name: exit 1 |
| `cicadas open-pr` | unchanged | warnings | `[BLOCK]` and the reason, exit 1 |
<!-- /amended: A1 -->
> Amended: see [A1](#a1)

## Operator Flows

1. A builder finds that a requirement needs to change and runs `cicadas amend` with the reason.
2. If the change affects work that is not built, the builder corrects `approach.md` and `tasks.md`.
3. When all partitions are merged, a reviewer runs the final check and saves it with `cicadas record review`.
4. `cicadas report` shows the result, and the pull request carries the same list.

## States and Feedback

| State | Report wording |
|---|---|
| All met, nothing different | Built as requested |
| Differences | 12 requirements: 10 met as written, 1 met as amended, 1 not met |
| No final check | Not checked |
| Code changed after the check | Out of date: the code changed after this check |
| No saved copy | Original not saved, so changes to the specs could not be checked |
| Silent edit | The original wording was changed without an amendment, with the document and line |

Independence wording:

- Checked by a different model with a fresh context
- Checked by a separate agent with a fresh context, using the same model
- Checked by a separate agent with a fresh context
- Checked by the same agent that built it

The last one is styled as a warning. Models are labelled "as reported by the agent". The reviewer's view is one of: reasonable, questionable, written after the code, not reviewed.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: Where the report shows malformed entries
- Date and stage: 2026-12-26, on initiative/spec-amendments at 890af8c
- Now: The table is unchanged except for `cicadas report NAME`: malformed entries are listed as warnings in the section "What changed from the original request", not under "Records used".
- Why: A malformed entry can hide a change, so it belongs beside the other silent edits, where it is a warning. The list of record files is folded away at the end of the page.
- By: builder agent (claude-opus-5-6)
- Approved by: same agent that built it (claude-opus-5-6)
- Effect: replaces
- Replaces: none
<!-- amendments:end -->
