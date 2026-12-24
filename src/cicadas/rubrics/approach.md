# Rubric: Approach

Strategy and partitioning into feature branches.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "approach",
  "criteria": [
    {
      "id": "approach.front-matter",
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
      "id": "approach.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Strategy",
          "Partitions (Feature Branches)",
          "Sequencing",
          "Risks & Mitigations"
        ],
        "level": 2
      }
    },
    {
      "id": "approach.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "approach.partitions-have-modules",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every partition declares its module scope.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "partitions_have_modules",
      "args": {}
    },
    {
      "id": "approach.partitions-independent",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Each partition can be reviewed and merged on its own and leaves the repo working.",
      "how_to_verify": "For each partition, describe the state after it merges."
    },
    {
      "id": "approach.acceptance-verifiable",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Partition acceptance criteria are machine-verifiable or flagged for manual review.",
      "how_to_verify": "Check each criterion names a command, test or observable output."
    },
    {
      "id": "approach.sequence-justified",
      "severity": "advisory",
      "kind": "judged",
      "statement": "The order of partitions and any dependencies are explained.",
      "how_to_verify": "Read Sequencing and confirm each dependency is stated."
    }
  ]
}
```
