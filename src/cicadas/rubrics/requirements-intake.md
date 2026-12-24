# Rubric: Requirements Intake

Applied by the drafting agent to the requirements source before any drafting. Answer each criterion pass or fail in intake.json; give a question for each failure.

Criteria are `deterministic` (run by `headless check`) or `judged` (applied by the drafting agent as a self-review, by the reviewer agent, and by the Eval 1 judge). A `blocking` failure must be fixed; an `advisory` one is reported.

```json rubric
{
  "type": "requirements-intake",
  "criteria": [
    {
      "id": "requirements-intake.states-a-goal",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The source states what should change and why.",
      "how_to_verify": "Find a sentence that names the desired outcome.",
      "question": "What outcome should this change produce, and for whom?"
    },
    {
      "id": "requirements-intake.has-acceptance-signal",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The source says, or clearly implies, what done looks like.",
      "how_to_verify": "Find an observable result that would show the work is complete.",
      "question": "What observable result shows this change is complete?"
    },
    {
      "id": "requirements-intake.identifies-affected-area",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The source identifies the code, product area or surface affected.",
      "how_to_verify": "Find a module, command, file, screen or system named.",
      "question": "Which part of the system should this change?"
    },
    {
      "id": "requirements-intake.no-contradiction",
      "severity": "blocking",
      "kind": "judged",
      "statement": "The source does not contradict itself.",
      "how_to_verify": "Compare requirements for conflicts.",
      "question": "Which of these conflicting statements is correct?"
    }
  ]
}
```
