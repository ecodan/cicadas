# Rubric: Tech Design

Architecture, interfaces, data models and sequencing.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "tech-design",
  "criteria": [
    {
      "id": "tech-design.front-matter",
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
      "id": "tech-design.progress-complete",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every Progress checklist item is checked.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "progress_complete",
      "args": {}
    },
    {
      "id": "tech-design.sections-present",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "Every required section exists and is not empty.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "sections_nonempty",
      "args": {
        "sections": [
          "Overview & Context",
          "Tech Stack & Dependencies",
          "Project / Module Structure",
          "Architecture Decisions (ADRs)",
          "Data Models",
          "API & Interface Design",
          "Implementation Patterns & Conventions",
          "Security & Performance",
          "Implementation Sequence"
        ],
        "level": 2
      }
    },
    {
      "id": "tech-design.no-placeholders",
      "severity": "blocking",
      "kind": "deterministic",
      "statement": "No template placeholders, TODO or TBD remain.",
      "how_to_verify": "Run `headless check`; the built-in check reports the failing items.",
      "check": "no_placeholders",
      "args": {}
    },
    {
      "id": "tech-design.interfaces-defined",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Every new command or interface has syntax, inputs, outputs and errors.",
      "how_to_verify": "For each interface named in the design, locate its contract."
    },
    {
      "id": "tech-design.adr-rationale",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Each architecture decision states its rationale and rejected alternatives.",
      "how_to_verify": "Read each ADR and confirm a reason and at least one alternative."
    },
    {
      "id": "tech-design.satisfies-requirements",
      "severity": "blocking",
      "kind": "judged",
      "statement": "Every requirement is addressed by a component or decision.",
      "how_to_verify": "Trace each requirement to a section."
    },
    {
      "id": "tech-design.dependencies-declared",
      "severity": "blocking",
      "kind": "judged",
      "statement": "New dependencies are listed under 'New dependencies introduced'.",
      "how_to_verify": "Compare imports implied by the design with the declared list."
    }
  ]
}
```
