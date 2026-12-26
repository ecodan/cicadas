---
summary: "Specs travel one way. Kickoff saves the approved wording, later changes are appended as amendments, a final check compares the code with both, and the build report lists every difference. Reflect only serves work that is not built yet."
phase: "clarify"
when_to_load:
  - "When checking goals, scope or acceptance criteria of spec amendments."
depends_on: []
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/emergence"
  - "src/cicadas/companions/cicadas-pr-prep"
  - "tests"
index:
  problem_statement: "## Problem Statement"
  goals_and_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  success_criteria: "## Success Criteria"
  functional_requirements_and_acceptance_criteria: "## Functional Requirements and Acceptance Criteria"
  risks_and_rollback: "## Risks and Rollback"
  observability_and_testing_expectations: "## Observability and Testing Expectations"
next_section: "Problem Statement"
---

# Technical Brief: spec-amendments

## Progress

- [x] Problem Statement
- [x] Goals and Non-Goals
- [x] Affected Modules
- [x] Success Criteria
- [x] Functional Requirements and Acceptance Criteria
- [x] Risks and Rollback
- [x] Observability and Testing Expectations

## Problem Statement

Reflect rewrites specs to match the code before every commit, and code review then checks the code against the rewritten specs. A builder can build the wrong thing, move the goalposts and pass. The rewriting also costs tokens and serves nobody once the work is built.

## Goals and Non-Goals

### Goals

- The approved wording stays readable to the end of the build.
- Each change to it is visible, explained and attributed.
- Changes of course reach the partitions that are not built yet.
- An amendment never stops a run, and no step needs a human.

### Non-Goals

- Bug fixes and tweaks: their one file mixes the request with the task list.
- Making any check mandatory beyond the two blocks in FR-6.
- The tuning skill.
- Changing who may merge a pull request.
- Preventing forgery by an agent with write access. Tampering is made visible.

## Affected Modules

- `src/cicadas/scripts`: new `amend.py`, `amendments.py` and `report_changes.py`; `kickoff.py`, `prune.py`, `build_record.py`, `report.py`, `report_view.py`, `open_pr.py`, `command_registry.py`, `archive.py`, `create_lifecycle.py`, `tutorial.py`
- `src/cicadas/emergence`: `code-review.md`, `clarify.md`, new `final-check.md`
- `src/cicadas/companions/cicadas-pr-prep`: `SKILL.md`, `scripts/pr_prep.py`
- `src/cicadas/SKILL.md`, `src/cicadas/implementation.md`, `src/cicadas/headless/HEADLESS.md`, `src/cicadas/templates`, and the repository docs

## Success Criteria

- Rewording a sentence in a saved document without an amendment makes `cicadas amend NAME --check` fail and `open-pr` refuse.
- A build report lists a difference that only the reviewer found, above the recorded ones.
- No Cicadas instruction tells an agent to update specs before every commit or to match finished code.

## Functional Requirements and Acceptance Criteria

### FR-1 Save the original at kickoff
Kickoff copies `requirements.md`, `prd.md`, `ux.md`, `technical-brief.md`, `operator-experience.md` and `tech-design.md`, where present, into `original/` in the build folder.

Acceptance:
- After kickoff each copy is byte-identical to its document, and the folder is archived with the specs.
- Tweaks and bugs get no `original/`.
- `prune` and `abort` remove `original/` when they return specs to drafts, and a new kickoff saves a new copy.
- A copy that fails stops kickoff before any file moves or anything is registered.
- The instructions say to commit `original/` at kickoff.

### FR-2 Append amendments with a command
`cicadas amend` tags the original text and appends an entry.

Acceptance:
- Tags wrap a line, several paragraphs, a table or a code block, and sit outside any code fence. A visible link follows the closing tag.
- The entry records what it changes, date and stage, the new version, why, who made it and with which model, who approved it, the effect, and what it replaces.
- A second change to a block names the one it replaces and the tag lists both.
- An added requirement gets an entry and no tags.
- A match inside a code fence or a table is widened to the whole fence or table.
- The command writes nothing and exits 1 when the text is not found, matches more than once, lies in an already amended block, or the document is `requirements.md`, a plan document or not kicked off.

### FR-3 Detect silent edits
`cicadas amend NAME --check` compares each document with its saved copy.

Acceptance:
- In amendable documents only well-formed tags, links and entries, front matter, blank lines and trailing spaces may differ. Any other difference exits 1 and names the document and line.
- Any change to `requirements.md` fails, including front matter and added tags.
- Text in the Amendments section that is not an entry, a section that is not closed or not last, a tag without an entry, an entry whose tag is missing, and a repeated number fail.
- After `prune` or `abort`, a new kickoff starts a new baseline, on whichever branch the earlier one was committed, and the check reports the restart.
- An entry that was committed and later changed or removed fails. Renumbering after a merge does not.
- A saved copy that differs from the version this build first committed fails, also after it was deleted and added again, or archived, edited and unarchived. A saved copy or document that is missing now but was saved fails.
- An uncommitted saved copy, and an amendable document added after kickoff, are reported and do not fail.
- Example tags inside a code block, fenced or indented, are ordinary text.
- A build that never had a saved copy prints "original not saved" and exits 0.

### FR-4 Record the final check
`cicadas record review --kind requirements` accepts `--changes FILE` with a result per requirement and a list of differences.

Acceptance:
- Each requirement is `met`, `amended` or `not met` and has evidence. The counts are computed from the list.
- Each amendment can be judged: whether it is reasonable, its true effect, and whether it was written after the code it excuses.
- Each unrecorded difference has the original, what was built, why, and the reviewer's view.
- A malformed file is refused with a message naming the problem, and nothing is recorded.
- The record says whether the reviewer was the builder or separate, and which model did each. The existing `--met`/`--of` form still works.

### FR-5 Show the differences in the build report
A section "What changed from the original request" follows "What was built".

Acceptance:
- It shows the count, how independent the check was, and a table: original, built, why, source, reviewer's view.
- Order: unrecorded differences, then loosened or removed, then the rest. An amendment counts as loosening if either the builder or the reviewer says so, and a disagreement is shown.
- An amendment the reviewer did not mention still appears, marked "not reviewed".
- Each amendment shows who approved it, and its source links to the document.
- Design changes that do not affect the request are listed separately and are not counted.
- "Built as requested" appears only when a current check found every requirement met, there are no differences and FR-3 passes. Without a check it says "Not checked"; without a saved copy, "original not saved".
- Tweaks and bugs do not have the section.

### FR-6 Carry it to the pull request
Acceptance:
- `cicadas report NAME --changes` prints the count, the independence line and the lists as Markdown, and the pull request instructions include them.
- `open-pr` refuses when FR-3 fails, and on an initiative branch when the final check has a requirement that is not met, neither as written nor as amended. A later skip or a result without the per-requirement list does not lift this.
- An uncommitted saved copy, loosened requirements, self-approval and a missing final check are warnings only.
- The PR prep verdict reports the same unmet requirements as blockers and a self-run check as a note.

### FR-7 Point Reflect at unfinished work
Acceptance:
- Reflect runs when a partition finishes or changes course. It asks whether an unfinished partition would build the wrong thing from the specs as written.
- If no, only the task is ticked. If yes, the needed lines of `approach.md` and `tasks.md` are corrected, tagged documents are amended, and a partition already underway is signalled. With nothing left to build there are no plan updates.
- A departure from the request or a design decision always gets an amendment. Renames and helper files do not.
- Code review does not block on files or names missing from the specs. An unrecorded change to a design decision is advisory.
- The PR prep skill no longer requires specs to match the code.

### FR-8 Describe the final check and who approves
Acceptance:
- One instruction file tells a reviewer to compare the code with the saved original and the amendments, judge each amendment's reason, effect and timing, and list unrecorded differences.
- It recommends a different model with a fresh context, says the builder does it when that is impossible, and says to record what happened.
- The initiative completion steps run it after all features merge and before canon and archive, in interactive and headless mode.

### FR-9 Keep abandoned designs out of canon
Acceptance:
- The canon instructions say the code wins, a decision the code contradicts is left out, and the latest amendment replaces the original text.

## Risks and Rollback

- **False alarms** from harmless formatting would teach people to ignore the check. Mitigation: ignore front matter, blank lines and trailing spaces, and test every block type.
- **Two parallel partitions both add A2.** Git reports a conflict in the Amendments section; the check fails on a repeated number.
- **The builder marks its own work.** Shown as such in the report and the pull request.
- Rollback: revert the pull request. Extra tags and `original/` folders are harmless to older versions.

## Observability and Testing Expectations

- `amend` emits a `spec.amended` event with the document, number and effect.
- Tests use real files and real git repositories. New code is fully covered, and the whole suite passes.
