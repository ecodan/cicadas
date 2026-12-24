# Rubric: Consistency Findings

Output of the Consistency Check for an initiative: what was resolved and what is still open.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "consistency-findings",
  "criteria": [
    {
      "id": "consistency-findings.sections",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Both `## Resolved` and `## Unresolved` exist; use `- none` when empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Resolved",
          "Unresolved"
        ]
      }
    },
    {
      "id": "consistency-findings.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "consistency-findings.checked-all-docs",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Findings show every approved document was compared with the others.",
      "how_to_verify": "Confirm each document appears in at least one comparison or is named as clean."
    }
  ]
}
```
