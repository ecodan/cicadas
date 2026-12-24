# Rubric: Operator Experience

Describes how operators or agents use the changed surfaces: commands, files, flows, states.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "operator-experience",
  "criteria": [
    {
      "id": "operator-experience.front-matter",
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
      "id": "operator-experience.progress-complete",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every Progress checklist item is checked.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "progress_complete",
      "args": {}
    },
    {
      "id": "operator-experience.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Operator Goals and Constraints",
          "Affected Surfaces",
          "Operator Flows",
          "States and Feedback"
        ],
        "level": 2
      }
    },
    {
      "id": "operator-experience.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "operator-experience.surfaces-specified",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Every command, file or message the change touches has inputs, outputs and failure behaviour.",
      "how_to_verify": "List each surface and confirm the three are stated."
    },
    {
      "id": "operator-experience.matches-brief",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Surfaces and flows agree with the technical brief.",
      "how_to_verify": "Cross-check command names, exit codes and file names with the brief."
    }
  ]
}
```
