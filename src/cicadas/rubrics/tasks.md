# Rubric: Tasks

Ordered, testable tasks grouped by partition.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "tasks",
  "criteria": [
    {
      "id": "tasks.front-matter",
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
      "id": "tasks.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [],
        "level": 2
      }
    },
    {
      "id": "tasks.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "tasks.map-to-partitions",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every partition has a tasks section and every tasks section maps to a partition; task ids are unique.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "tasks_map_to_partitions",
      "args": {}
    },
    {
      "id": "tasks.cover-requirements",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every requirement ID (FR-n in technical-brief.md, FR-X.Y or a titled bold ID in prd.md) is cited by at least one task, outside code fences.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "tasks_cover_requirements",
      "args": {}
    },
    {
      "id": "tasks.testable",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Each task is small, concrete and has an observable done state.",
      "how_to_verify": "Sample tasks; confirm each could be checked off by evidence."
    },
    {
      "id": "tasks.ordered",
      "severity": "advisory",
      "kind": "judged",
      "statement": "Tasks within a partition are in a workable order.",
      "how_to_verify": "Check no task depends on a later one."
    }
  ]
}
```
