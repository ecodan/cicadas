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
| `scripts/kickoff.py`, `prune.py` | Save and remove `original/` |
| `scripts/open_pr.py` | The two refusals and the warnings |
| `emergence/final-check.md` (new) | Reviewer instructions |

## Architecture Decisions (ADRs)

**ADR-1: Save copies in `original/`, not only a hash or a commit.** Copies give exact line differences, work without git and survive a squash merge. Rejected: a hash (cannot show what changed); a kickoff commit (lost by squash or rebase).

**ADR-2: Compare lines after removing Cicadas marks from both sides.** The comparison drops front matter, tag lines, the visible link lines, the Amendments section, blank lines and trailing spaces from both texts. Stripping both sides means example tags inside a document cannot cause a false alarm. Rejected: undoing the edits one by one, which breaks on hand-made merges.

**ADR-3: The Amendments section has its own start and end markers.** A document may already have a heading with that name, and text after the section must still be compared.

**ADR-4: Tampering with a saved copy is judged against the commit that added it.** The baseline is the newest commit that added the file under `active/{name}/original/`; a different current blob fails. A new kickoff after `prune` adds the file again, so it gets a new baseline. If history does not hold that commit, the check says so and does not fail.

**ADR-5: A block already inside an amendment is changed only with `--replaces`.** Nested or overlapping tags would leave no single current version. The new entry restates the whole block. Rejected: nested tags.

**ADR-6: The final check extends the existing requirements record.** Readers and the PR prep script already use it. Rejected: a new file with its own staleness rules.

**ADR-7: The report joins sources, it does not trust one.** Amendments come from the documents, unrecorded differences and views from the check, integrity from the comparison. An amendment the reviewer omitted is still shown.

## Data Models

Document lists in `amendments.py`:

- `FROZEN = ("requirements.md",)`
- `AMENDABLE = ("prd.md", "ux.md", "technical-brief.md", "operator-experience.md", "tech-design.md")`

Entry in a document. Values of several lines are indented by two spaces under their label.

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
  "differences": [{"original": "…", "built": "…", "why": "", "amendment": "prd.md A1", "view": "reasonable | questionable | written after the code", "scope": "request | design"}]
}
```

`amendment` may be null. `why` may be empty, shown as "not explained". `scope` defaults to `request`.

## API & Interface Design

```
cicadas amend NAME --doc DOC (--text T | --text-file F | --section HEADING | --replaces An | --new) \
    (--now T | --now-file F) --why T --effect E --by human|agent [--model M] \
    --approved-by human|separate|same [--approver-model M] [--title T] [--stage T]
cicadas amend NAME --check [--json]
```

- `--text` must match whole lines. A match inside a code fence is widened to the whole fence. `--section` takes a heading's text and covers it to the next heading of the same or higher level.
- `--new` is for an addition and requires `--title` and `--effect adds`. For an entry without tags, `--replaces` writes no tags either.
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

`cicadas record review ... --kind requirements --changes FILE [--builder-model M]`: `--changes` with another kind, together with `--met`/`--of`, or with `--verdict pass` while a requirement is not met is refused.

`cicadas report NAME --changes`: prints `as_markdown` and writes no file.

`open-pr`: for a registered branch or `initiative/{name}`, find the build folder in `active/` or `archive/`. Refuse on any problem from `problems`. On `initiative/{name}` also refuse when the latest requirements record has a result `not met`. Warn when there is no check, it is out of date, or it was a self-check, and for each amendment that loosens or removes.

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
