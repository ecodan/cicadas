
This document defines the rules for an **Implementation Agent**. These rules prevent agents from "running amok" and ensure changes are made within the correct safety boundaries.

## 1. The Hard Stop
These rules are defaults. A direct instruction from the Builder overrides one, as set out under **Override** in `SKILL.md`; an override never reaches a later step such as opening, merging or archiving.
An agent MUST stop and wait for human review after the **Emergence** phase (generating `tasks.md`).
- **Rule**: Do not start implementing code until the user explicitly says "Kickoff" or "Start a Feature".
- **Why**: The `tasks.md` file often needs human correction for granularity and parallelism.

## 2. Identity Check (Branch Safety)
Before touching any project source code, an agent MUST verify its environment.
- **Rule**: You must only write code if you are on a **registered feature branch** or a **task branch** forked from one. Check `.cicadas/registry.json`.
- **Constraint**: No direct code changes to `main`, `master`, or initiative branches are permitted.

## 3. Execution Scope
When working on a branch:
- **Rule**: Only implement the tasks assigned to your current feature branch partition.
- **Rule**: If you discover that a task requires changing files outside your declared modules, STOP and notify the user.

## 4. Specs Travel One Way (Tasks, Reflect, Amendments, Code Review)
- **Rule**: Mark a finished task `- [x]` in `.cicadas/active/{initiative}/tasks.md`. Do not rewrite specs to match code that is already written.
- **Rule**: When a partition finishes or changes course, run **Reflect**: correct only what an unfinished partition relies on in `approach.md` and `tasks.md`.
- **Rule**: Never reword `prd.md`, `ux.md`, `technical-brief.md`, `operator-experience.md` or `tech-design.md` after kickoff. If the work must depart from what was asked for, or from a design decision, record it with `cicadas.py amend` before writing that code. `requirements.md` is frozen.
- **Rule**: Before a `feat/`, `fix/` or `tweak/` branch is complete, or a PR is opened from it, commit, then have **code review** and **security review** done as `emergence/code-review.md` says: each by its own new agent when one can be started. Fix Blocking findings, commit and review again, then commit the review records.
- **Why**: The specs steer work that is not built yet. The original wording is what the finished work is checked against, so it must not move.

## 4b. Pause at `Open PR` Tasks (Hard Stop)
When executing a `tasks.md` checklist and the next unchecked task matches the pattern `- [ ] Open PR: ...`:
- **Rule**: STOP. Do NOT mark it complete. Do NOT merge. Do NOT proceed to the next task.
- **Advice**: First use the `cicadas-pr-prep` skill; if your harness does not list it, see "Before Opening a PR" in `{cicadas-dir}/operations/feature.md`.
- **Rule**: Run `open_pr.py` to open the PR, then surface the PR URL to the Builder and explicitly state: *"Waiting for merge approval before continuing."*
- **Rule**: Only after the Builder explicitly confirms the PR has been merged should the agent mark the task `- [x]` and continue with subsequent tasks.
- **Why**: `Open PR` tasks are human-gated checkpoints, not automatic steps. The implementation agent has no authority to merge — that is always a Builder decision.

## 5. Canon Only at Completion
- **Rule**: Write to `.cicadas/canon/` only at completion, once, on the integration branch (initiative, fix, tweak, or skill) immediately before opening the PR. Never write canon on `feat/` or `task/` branches during development.
- **Why**: Canon is replaced, not merged. Synthesizing once, after all features are merged and the code is final, keeps canon accurate and avoids merge conflicts from partial canon on feature branches.

## 6. Synthesis
When an initiative is complete (all features merged into the initiative branch):
- **Rule**: Run the final check (`emergence/final-check.md`), then synthesize canon on the initiative branch, then archive and commit, all before opening the single PR to `main`.
- **Rule**: Do not archive active specs until the Builder reviews the synthesized canon.
- **Why**: The PR then carries code + canon + archive, so no follow-up commit is needed on `main` after the merge.

## 7. Registry Integrity
- **Rule**: NEVER manually edit `registry.json`.
- **Constraint**: ALWAYS use the provided CLI scripts (e.g., `branch.py`, `kickoff.py`, `status.py`) to manage system state.

## 8. Always Push to Remote
- **Rule**: Every branch creation and every merge to a long-lived branch MUST be followed by a `git push`.
  - New initiative branch (via `kickoff.py`): script handles `git push -u origin initiative/{name}`.
  - New feature branch (via `branch.py`): script handles `git push -u origin {name}`.
  - After merging a feature branch into the initiative branch: `git push origin initiative/{name}`.
  - After merging the initiative branch into `main` and after the final canon commit: `git push origin main`.
- **Why**: Collaborators and CI/CD systems depend on the remote. Local-only branches and merges are invisible to the team.

## 9. Emit Task Completion Events
After marking a task checkbox `- [x]` in `tasks.md`, emit a `task.complete` event:
```
python {cicadas-dir}/scripts/emit_event.py \
  --initiative {name} --type task.complete \
  --data '{"task_id": "<id>", "summary": "<one-line summary>"}'
```
- **Rule**: Use `check=False` (or the equivalent try/except wrapper) — emit failure must never abort the primary operation.
- **Why**: Allows automated drivers (e.g., Chorus) to observe task-level progress without polling spec files.

## 10. Emit Partition Completion Events
When all tasks in a partition are marked `- [x]` and before opening the partition PR, emit a `partition.complete` event:
```
python {cicadas-dir}/scripts/emit_event.py \
  --initiative {name} --type partition.complete \
  --data '{"partition": "<branch-name>", "summary": "<what was built>", "canon_entry": "<suggested canon update>", "notes_for_evaluator": "<acceptance criteria notes>"}'
```
- **Rule**: `summary` is required. `canon_entry` and `notes_for_evaluator` are optional but strongly encouraged for automated evaluation.
- **Rule**: Emit before opening the PR so the event is captured in the same active spec window as the implementation.
- **Why**: Provides structured, machine-readable signal that a partition is ready for review — distinct from the PR itself.

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
