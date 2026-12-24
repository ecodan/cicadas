# Rubric: PRD

Defines what is built and why for product initiatives.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "prd",
  "criteria": [
    {
      "id": "prd.front-matter",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "The document carries the full front matter contract.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "front_matter_keys",
      "args": {
        "keys": [
          "summary",
          "phase",
          "when_to_load",
          "depends_on",
          "modules",
          "index",
          "next_section"
        ]
      }
    },
    {
      "id": "prd.progress-complete",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every Progress checklist item is checked.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "progress_complete",
      "args": {}
    },
    {
      "id": "prd.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Executive Summary",
          "Success Criteria",
          "User Journeys",
          "Scope",
          "Functional Requirements",
          "Non-Functional Requirements"
        ],
        "level": 2
      }
    },
    {
      "id": "prd.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "prd.problem-grounded",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The problem and the people affected are stated concretely, not generically.",
      "how_to_verify": "Read the Executive Summary; confirm it names who is affected and what hurts today."
    },
    {
      "id": "prd.success-measurable",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Each success criterion is observable and measurable.",
      "how_to_verify": "For each success criterion, confirm a reader could decide pass or fail without asking anyone."
    },
    {
      "id": "prd.requirements-testable",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Every functional requirement can be verified by a test or inspection.",
      "how_to_verify": "Pick each requirement; confirm it names an observable behaviour."
    },
    {
      "id": "prd.covers-source",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Every requirement in the original source appears in the PRD or is explicitly out of scope.",
      "how_to_verify": "Walk the source requirements and locate each one in the PRD."
    }
  ]
}
```
