---
summary: "A pure parsing module (amendments.py), a command (amend.py) and a report module (report_changes.py). Kickoff saves original/; the final check is an extended requirements record in checks.jsonl; the rest is instruction text."
phase: "tech-design"
when_to_load:
  - "When implementing or reviewing any spec-amendments script."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/emergence"
  - "src/cicadas/companions/cicadas-pr-prep"
  - "tests"
index:
  overview_context: "## Overview & Context"
  tech_stack_dependencies: "## Tech Stack & Dependencies"
  project_module_structure: "## Project / Module Structure"
  architecture_decisions_adrs: "## Architecture Decisions (ADRs)"
  data_models: "## Data Models"
  api_interface_design: "## API & Interface Design"
  implementation_patterns_conventions: "## Implementation Patterns & Conventions"
  security_performance: "## Security & Performance"
  implementation_sequence: "## Implementation Sequence"
next_section: "Overview & Context"
---

# Tech Design: spec-amendments

## Progress

- [x] Overview & Context
- [x] Tech Stack & Dependencies
- [x] Project / Module Structure
- [x] Architecture Decisions (ADRs)
- [x] Data Models
- [x] API & Interface Design
- [x] Implementation Patterns & Conventions
- [x] Security & Performance
- [x] Implementation Sequence

## Overview & Context

Kickoff saves the approved documents. `cicadas amend` appends changes and verifies that nothing else moved. The final check is saved in `checks.jsonl`. The report and `open-pr` read both. All other work is instruction text.

## Tech Stack & Dependencies

Python 3.11 standard library and git.

**New dependencies introduced:** none.

## Project / Module Structure

| File | Responsibility |
|---|---|
| `scripts/amendments.py` (new) | Document lists, saving originals, parsing and writing tags and entries, comparison. No command line |
| `scripts/amend.py` (new) | The `amend` command |
| `scripts/report_changes.py` (new) | Joins amendments, the final check and the comparison into one result; writes it as Markdown |
| `scripts/build_record.py` | `--changes`, `--builder-model` |
| `scripts/report_view.py`, `report.py` | The section, the to-do lines, `--changes` |
| `scripts/kickoff.py`, `prune.py`, `abort.py` | Save and remove `original/` |
| `scripts/open_pr.py` | The two refusals and the warnings |
| `emergence/final-check.md` (new) | Reviewer instructions |

## Architecture Decisions (ADRs)

**ADR-1: Save copies in `original/`, not only a hash or a commit.** Copies give exact line differences, work without git and survive a squash merge. Rejected: a hash (cannot show what changed); a kickoff commit (lost by squash or rebase).

**ADR-2: Compare lines after removing well-formed Cicadas marks.** For amendable documents the comparison drops front matter, marks that match the grammar below, blank lines and trailing spaces, then compares line by line. Marks count only at the start of a line and outside a code fence, so fenced and indented examples are ordinary text on both sides. Anything that does not match the grammar exactly stays in and shows as a difference. `requirements.md` is compared whole, ignoring only line-ending style. Rejected: undoing the edits one by one, which breaks on hand-made merges.

**ADR-3: The Amendments section has its own start and end markers.** A document may already have a heading with that name. The section must be the last thing in the document, be closed, and hold only entries; anything else is a problem, so text cannot hide there.

**ADR-4: Tampering with a saved copy is judged against the commit that added it.** The baseline is the first version of each file committed under `active/{name}/original/` in this build's history. Any other current content fails, and so does a file that history has and the folder lacks. Deleting and adding a copy again does not reset it. A commit that adds the copies while its parent has no `active/{name}` folder at all is a new kickoff and does reset it, on whichever branch it was committed: this covers `prune`, `abort` and a reused name. The exception is an unarchive, recognised because an archive folder of this build's name in the parent is gone in that commit; it does not reset. When a kickoff replaced an earlier one, the check says so as a remark. Without git or a commit, the check reports that and does not fail. Rejected: the newest commit that added the file, which any delete and re-add would reset.

**ADR-5: A block already inside an amendment is changed only with `--replaces`.** Nested or overlapping tags would leave no single current version. The new entry restates the whole block. Rejected: nested tags.

**ADR-6: The final check extends the existing requirements record.** Readers and the PR prep script already use it. Rejected: a new file with its own staleness rules.

<!-- amended: A1 -->
**ADR-8: Entries are append-only, judged by history.** Every entry ever committed for the document in this build must still be present with the same text, ignoring its number and its `Replaces` line, because a merge of two partitions may renumber them. The history starts at the same kickoff as in ADR-4. Rejected: a checksum in each entry, which the same edit could rewrite.
<!-- /amended: A1 -->
> Amended: see [A1](#a1)

**ADR-9: Originals are copied inside drafts before the move.** Kickoff writes `drafts/{name}/original/` first and removes it if a copy fails, so a failure leaves everything as it was. Rejected: copying after the move, which would leave a half-finished kickoff.

**ADR-7: The report joins sources, it does not trust one.** Amendments come from the documents, unrecorded differences and views from the check, integrity from the comparison. An amendment the reviewer omitted is still shown.

## Data Models

Document lists in `amendments.py`:

- `FROZEN = ("requirements.md",)`
- `AMENDABLE = ("prd.md", "ux.md", "technical-brief.md", "operator-experience.md", "tech-design.md")`

Marks, each alone on a line at column 0. The closing tag repeats the opening tag's numbers, and the link line directly follows it with the same numbers.

```
<!-- amended: A1, A2 -->
<!-- /amended: A1, A2 -->
> Amended: see [A1](#a1), [A2](#a2)
```

Entry in a document. All eight labels are required, in this order. Values of several lines are indented by two spaces under their label.

```
<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: FR-4 Export
- Date and stage: 2026-12-26, on feat/export at a1b2c3d
- Now: Export runs in the background and notifies the user when done.
- Why: large accounts take over 40 seconds
- By: builder agent (model-x)
- Approved by: separate agent, fresh context (model-y)
- Effect: loosens
- Replaces: none
<!-- amendments:end -->
```

`Effect` is `loosens`, `tightens`, `replaces`, `adds` or `removes`. `Approved by` is `human`, `separate agent, fresh context (MODEL)` or `same agent that built it (MODEL)`.

Final check file and record. `--changes` reads the first form; the record stores both lists, `met` (met plus amended), `of` and `builder_model`.

```json
{
  "requirements": [{"id": "FR-4", "result": "met | amended | not met", "evidence": "test or file:line"}],
  "amendments": [{"amendment": "prd.md A1", "view": "reasonable | questionable | written after the code", "effect": "loosens", "note": ""}],
  "differences": [{"original": "…", "built": "…", "why": "", "view": "questionable", "scope": "request | design"}]
}
```

`amended` means met as amended; `not met` means neither the original nor its amendments are met. `amendments` judges recorded changes, and `effect` is the reviewer's own judgment. `differences` holds only what nobody recorded; `why` may be empty, shown as "not explained", and `scope` defaults to `request`. An amendment in `tech-design.md` belongs to the design list, others to the request. A judgment that names an amendment that does not exist is shown as a problem.

Which record counts: the newest requirements record with a per-requirement list. A later skip or `--met`/`--of` record does not replace it. When only a `--met`/`--of` record exists, the report shows its count and says that no list of differences was saved; it never says "Built as requested".

| `--by` | Models | Independence line |
|---|---|---|
| separate | differ | Checked by a different model with a fresh context |
| separate | same | Checked by a separate agent with a fresh context, using the same model |
| separate | builder's model not recorded (the `--met`/`--of` form) | Checked by a separate agent with a fresh context |
| self | any | Checked by the same agent that built it |

`separate` is defined in the help and instructions as an agent that started without the builder's conversation.

## API & Interface Design

```
cicadas amend NAME --doc DOC (--text T | --text-file F | --section HEADING | --replaces An | --new) \
    (--now T | --now-file F) --why T --effect E --by human|agent [--model M] \
    --approved-by human|separate|same [--approver-model M] [--title T] [--stage T]
cicadas amend NAME --check [--json]
```

- `--text` must match whole lines. Front matter and the Amendments section are never matched. A match inside a code fence or a table is widened to the whole of it. Tags around a list item are allowed: the document stays valid, and the list renders as separate lists around the item. `--section` takes a heading's text and covers it to the next heading of the same or higher level, or to the Amendments section.
- `--new` is for an addition and requires `--title` and `--effect adds`. For an entry without tags, `--replaces` writes no tags either, whatever its effect; the check follows `Replaces` back to the entry that added it.
- `--model` is required with `--by agent`, `--approver-model` with `--approved-by separate`. `same` uses `--model` and requires `--by agent`.
- A value containing a Cicadas marker is refused.
- Exit 0 recorded or clean; 1 refused or a problem found.

```python
# amendments.py
def save_originals(folder: Path) -> list[str]
def parse(text: str) -> list[Amendment]
def add(text: str, change: Change) -> tuple[str, str]        # new text, number; raises AmendError
def problems(folder: Path, root: Path) -> tuple[list[Problem], list[str]]   # failures, remarks
# report_changes.py
def collect(build_folder: Path, root: Path, stale: bool) -> Changes
def as_markdown(changes: Changes) -> str
```

`cicadas record review ... --kind requirements --changes FILE [--builder-model M]`: `--changes` without `--builder-model`, with another kind, together with `--met`/`--of`, or with `--verdict pass` while a requirement is not met is refused.

`cicadas report NAME --changes`: prints `as_markdown` and writes no file.

`open-pr`: for a registered branch or `initiative/{name}`, find the build folder in `active/` or `archive/`. Refuse on any problem from `problems`. On `initiative/{name}` also refuse when the record that counts has a result `not met`. Warn when a saved copy is not committed, when there is no check, it is out of date, or it was a self-check, and for each amendment that loosens or removes.

## Implementation Patterns & Conventions

- Type hints everywhere, imports at the top, plain `[OK]`, `[WARN]`, `[ERR]`, `[BLOCK]` output as elsewhere.
- Writes go to a temporary file and are moved into place.
- `emit` for the event, which never fails the command.
- Everything read from files is escaped in the page. In Markdown tables, pipes and line breaks are escaped.

## Security & Performance

Documents, entries and the check file are data and are never run. Paths are fixed names inside the build folder. The comparison is linear in document size; git is called a few times per document.

## Implementation Sequence

1. `amendments.py`, `amend.py`, kickoff and prune.
2. The record, the report and `open-pr`.
3. Instructions, PR prep and docs.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: ADR-8 what history compares
- Date and stage: 2026-12-26, on initiative/spec-amendments at 890af8c
- Now: As before, and also: a Replaces line must be `none` or one amendment number, a committed entry must still replace the same entry, and its tags must still enclose the same original wording. Numbers may change in a merge, so the replaced entry is identified by its text. A number used twice, as in an unfinished merge, is not used as evidence.
- Why: The final check found that a committed Replaces line could be rewritten without the check noticing, and that moving an entry's tags to another block would change the original wording the report shows.
- By: builder agent (claude-opus-5-6)
- Approved by: same agent that built it (claude-opus-5-6)
- Effect: tightens
- Replaces: none
<!-- amendments:end -->
