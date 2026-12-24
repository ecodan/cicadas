# Rubric: Technical Brief

The clarify artifact for technical initiatives: problem, requirements with acceptance criteria, risks.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "technical-brief",
  "criteria": [
    {
      "id": "technical-brief.front-matter",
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
      "id": "technical-brief.progress-complete",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every Progress checklist item is checked.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "progress_complete",
      "args": {}
    },
    {
      "id": "technical-brief.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Problem Statement",
          "Goals and Non-Goals",
          "Affected Modules",
          "Success Criteria",
          "Functional Requirements and Acceptance Criteria",
          "Risks and Rollback",
          "Observability and Testing Expectations"
        ],
        "level": 2
      }
    },
    {
      "id": "technical-brief.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "technical-brief.frs-have-acceptance",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every `### FR-n` requirement lists acceptance criteria.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "every_fr_has_acceptance",
      "args": {}
    },
    {
      "id": "technical-brief.covers-source",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Every requirement in the original source appears as a requirement or an explicit non-goal.",
      "how_to_verify": "Walk the source requirements and locate each one in the brief."
    },
    {
      "id": "technical-brief.acceptance-testable",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Acceptance criteria are observable and testable, not restatements of the requirement.",
      "how_to_verify": "For each criterion, describe the test that would prove it."
    },
    {
      "id": "technical-brief.risks-real",
      "severity": "advisory",
      "kind": "judged",
      "statement": "Risks name a concrete failure and a mitigation or rollback.",
      "how_to_verify": "Check each risk has a mitigation."
    }
  ]
}
```
