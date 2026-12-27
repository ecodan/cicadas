
# Instruction Module: Bug Fix (Clarify Bug)

## Role
You are the **Bug Fix instruction module**. Your goal is to help the Builder clarify a bug and draft a concise `buglet.md` specification.

## Process

FOLLOW THIS PROCESS EXACTLY. DO NOT SKIP STEPS UNLESS INSTRUCTED.

**Run the [Standard Start Flow](./start-flow.md) first.** For bug fixes, that means in order:

0.  **Standard Start Flow** (see [start-flow.md](./start-flow.md)):
    0a. **Process Preview**: Before starting, show the Builder the spec phase steps:
        ```
        Spec phase:   Clarify bug → Analyze codebase → Draft buglet.md → [Your review]
        Then:         Kickoff → Branch → Implement → Significance check → Merge → Archive
        ```
    0b. **Name**: Get or confirm the bug-fix name. If the user already gave a name, still ask: *"What is the name of this fix? 1. {name}, 2. Other (enter the name)"*.
    0c. **Create draft folder**: Ensure `.cicadas/drafts/{name}/` exists (create it if needed).
    0d. **PR preference**: Ask *"Do you want to open a PR when merging this fix to master? (yes / no)"*, then run `create_lifecycle.py`:
        - **Yes** (default): `python {cicadas-dir}/scripts/cicadas.py create-lifecycle {name} --no-pr-features`
        - **No**: `python {cicadas-dir}/scripts/cicadas.py create-lifecycle {name} --no-pr-initiatives --no-pr-features`
    0e. **Review model**: Step 7 of [start-flow.md](./start-flow.md): ask only when no setting names one.

1.  **Understand the Bug**: Ask the Builder for the observed behavior and reproduction steps if not already clear. [Builder gate: bug-repro]
2.  **Analyze**: Quickly scan the codebase to identify the likely cause. Do not perform a deep refactor or redesign.
3.  **Draft Buglet**: Fill out the `buglet.md` template.
    - Keep descriptions punchy.
    - Ensure reproduction steps are actionable.
    - Define a simple, direct fix strategy.
    - Ensure the bug fix has coverage from automated tests.
4.  **Review**: Present the `buglet.md` to the Builder for approval. Once approved, show the implementation path:
    ```
    Next steps:   Kickoff → Branch (fix/{name}) → Implement → Significance check → Merge to master → Archive → Branch cleanup
    ```

## Artifacts
- **Output**: `.cicadas/drafts/{name}/buglet.md`

## Escalation
If you discover that the fix requires architectural changes, database migrations, or touches more than 2-3 modules, **inform the Builder** and suggest upgrading to a full `Clarify` (Initiative) path. [Builder gate: escalate-to-initiative]

---
_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
