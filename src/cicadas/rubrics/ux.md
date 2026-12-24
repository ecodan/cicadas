# Rubric: UX Design

Defines the experience for product initiatives.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "ux",
  "criteria": [
    {
      "id": "ux.front-matter",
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
      "id": "ux.progress-complete",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every Progress checklist item is checked.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "progress_complete",
      "args": {}
    },
    {
      "id": "ux.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Design Goals & Constraints",
          "Key User Flows",
          "UI States"
        ],
        "level": 2
      }
    },
    {
      "id": "ux.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "ux.flows-complete",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Each user journey in the PRD has a flow with success, empty, and error states.",
      "how_to_verify": "Trace each PRD journey to a flow and its states."
    },
    {
      "id": "ux.copy-consistent",
      "severity": "advisory",
      "kind": "judged",
      "statement": "Messages and labels use consistent terms with the PRD.",
      "how_to_verify": "Scan copy for terms that differ from the PRD."
    }
  ]
}
```
