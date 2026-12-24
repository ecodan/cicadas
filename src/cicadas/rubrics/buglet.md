# Rubric: Buglet

Single-document spec for a bug fix.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "buglet",
  "criteria": [
    {
      "id": "buglet.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Problem Description",
          "Reproduction Steps",
          "Proposed Fix",
          "Tasks"
        ],
        "level": 2
      }
    },
    {
      "id": "buglet.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "buglet.reproducible",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Reproduction steps are concrete enough to write a failing test.",
      "how_to_verify": "Check inputs, expected and actual results are stated."
    },
    {
      "id": "buglet.no-architecture-change",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The fix is isolated; no migration or new dependency.",
      "how_to_verify": "Read Proposed Fix; if it needs either, it must escalate to an initiative."
    }
  ]
}
```
