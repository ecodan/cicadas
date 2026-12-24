# Rubric: Tweaklet

Single-document spec for a small enhancement.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "tweaklet",
  "criteria": [
    {
      "id": "tweaklet.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Intent",
          "Proposed Change",
          "Tasks"
        ],
        "level": 2
      }
    },
    {
      "id": "tweaklet.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "tweaklet.small-enough",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The change is under about 100 lines, adds no dependency, and does not change a persisted data format (stored field names or file layout) or need compatibility handling for existing data.",
      "how_to_verify": "Estimate the change from Proposed Change. A rename of a stored field, a new file layout, or any read-time fallback or conversion for existing data counts as a migration even when the code change is small. If any of these apply, do not draft a tweaklet: run `cicadas headless scope {name} --type initiative --reason \"...\"`."
    },
    {
      "id": "tweaklet.covers-source",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The change addresses the original request fully.",
      "how_to_verify": "Compare Intent with the source."
    }
  ]
}
```
