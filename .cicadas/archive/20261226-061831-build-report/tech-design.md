---
summary: "Two stdlib modules: `report_evidence.py` finds the folder, reads records and evaluates a gate table into states with evidence, showing open or `no record` when evidence is ambiguous; `report.py` renders one escaped, script-free HTML page. `get_events` gains an optional folder argument. Git merge commits, not text, prove merges and the final PR."
phase: "tech"
when_to_load:
  - "When implementing or reviewing gate rules, stage rules, record lookup or HTML output."
  - "When adding a gate or a new kind of evidence."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/report.py"
  - "src/cicadas/scripts/report_evidence.py"
  - "src/cicadas/scripts/get_events.py"
  - "src/cicadas/scripts/command_registry.py"
index:
  overview: "## Overview & Context"
  stack: "## Tech Stack & Dependencies"
  structure: "## Project / Module Structure"
  adrs: "## Architecture Decisions (ADRs)"
  data_models: "## Data Models"
  interfaces: "## API & Interface Design"
  conventions: "## Implementation Patterns & Conventions"
  security_performance: "## Security & Performance"
  implementation_sequence: "## Implementation Sequence"
next_section: "Overview & Context"
---

# Tech Design: build-report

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

**Summary:** `load(name)` finds the folder and reads its records into a `Build`. `evaluate(build)` turns the gate table and stage rules into states with evidence. `render(...)` writes HTML. Only `load` touches files or git, so the rules are pure and easy to test.

### What the records really contain

Checked against all 58 archive folders:

- `tasks.md` uses only `[x]` and `[ ]`. There is no skip mark. Partition headings vary: `## Partition: feat/x`, `## Partition 1: feat/x`, `## Partition 3: Title (`feat/x`)`.
- One line often covers several gates: "Reflect: update active specs, run the full suite and lint, and run Code Review on the branch."
- 24 folders have `events.jsonl`. `partition.complete` appears in only 3. `pr.opened` appears once, for a feature branch, never for a final PR (see `decisions.md`).
- 4 folders have `review.md`. It is overwritten by each review, and its heading names the branches it covered.
- `index.json` starts in March 2026 and names entries `x`, `initiative/x` or `feat/x`. It holds summaries, not gate results.
- Merge commits are the most reliable merge record: `Merge feat/x into initiative/y`, and `Merge pull request #N from owner/initiative/y`.
- Branch names repeat across initiatives (`feat/docs-release` appears twice), so a branch name alone does not identify a merge.

### Cross-Cutting Concerns

1. **Missing is a result.** Absent records give `no record`, never an exception or a guess.
2. **Ambiguous is not done.** Unclear evidence gives open or `no record`.
3. **All file and git text is untrusted** and is escaped when rendered.

### Brownfield Notes

`get_events` reads only `active/` and `drafts/` today, so archived logs need a new argument. It also crashes on a line that is not an object, a timestamp that is not a string, and invalid UTF-8. `status._is_merged_into` is not reused: it can report a new branch with no work as merged once its parent moves on. `history.py` supplies the command shape (generate, print path, `--output`) but not its folder-name parser, which splits at the wrong dash.

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python standard library, as in the other scripts | Constraint |
| **HTML** | f-strings plus `html.escape` | Same pattern as `history.py` |
| **Testing** | `unittest` on real folders and git repositories | Project convention |

**New dependencies introduced:**
- none

## Project / Module Structure

```
src/cicadas/scripts/
├── report_evidence.py     # records, gate table, stage rules
├── report.py              # command line and HTML
├── get_events.py          # [MODIFIED] optional folder argument
└── command_registry.py    # [MODIFIED] register `report`
tests/
├── test_report.py             # new
├── test_get_events.py         # [MODIFIED] folder argument, non-object line
├── test_cli.py                # [MODIFIED] command listed
└── test_templates.py          # [MODIFIED] gate instruction present
```

## Architecture Decisions (ADRs)

### ADR-1: Gates are rows; evidence kinds are functions

**Decision:** `GATES` is a tuple of `Gate` rows. Each row names one or more rules, and each rule names a resolver in `RESOLVERS` (`task`, `verdict`, `canon_commit`, `final_pr`). One function combines the evidence for every gate.

**Rationale:** `quality-gates` can later add a resolver for explicit records and list it in the rows; the renderer does not change. Rejected: an `if` per gate (what the source forbids), and a JSON config file (nobody needs to edit gates per project yet).

**Affects:** `report_evidence.py`

### ADR-2: What proves each gate

**Decision:** Only the evidence below counts. "Per partition" gates must be covered for every partition.

| Gate | Evidence for done | Scope |
|------|-------------------|-------|
| Tests | Checked task: "Run" + "suite" or "tests", alone or after any of: the, full, whole, entire, complete, all, existing, unit, test, project; or `pytest` with no path | Per partition |
| Lint | Checked task: "Run" + ruff, lint or `ruff check ...` | Per partition |
| Deep code review | `review.md` verdict `PASS` or `PASS WITH NOTES`, or checked task "Run Code Review". `BLOCK` is always open | Per partition |
| Security review | Checked task "[Run/Perform/Complete] security review" | Build |
| Requirement alignment | Checked task "[Check/Verify/Confirm] requirement alignment" | Build |
| QA testing | Checked task "[Run/Perform/Complete] QA testing" | Build |
| Reflect | Checked task "Reflect" or "Run Reflect" | Per partition |
| Docs update | Checked task "Run update-docs", "Run the update-docs skill" or "Update docs / documentation" | Build |
| Manual verification | Checked task "[Run/Perform/Complete] manual verification / testing" | Build |
| Canon synthesis | The commit that added the archive folder also added or changed a `.md` file in `.cicadas/canon/` other than the generated `repo-context.md`, and added no other archive folder; or a checked task "Update / Synthesize canon" | Build |
| Final PR | A merge commit that belongs to this build (ADR-4) | Build |

`review.md` covers the partitions its heading names, with or without the `feat/` prefix. The final branch name covers the whole build. Any other heading covers nothing, so the gate shows open.

**Rationale:** Each row is a direct record of the work. Rejected: counting the security scan inside code review as a security review, or spec consistency findings as requirement alignment, because they answer different questions.

**Affects:** `GATES`, page evidence text

### ADR-3: The gate must be the task's leading instruction

**Decision:** Remove the id comment and bold marks. The text must then begin with the gate action, and the gate name must be followed by punctuation, the end of the line, or a joining word (`in`, `on`, `with`, `and`, `plus`, `against`). For Tests only `and` and `plus` join, because the others can narrow the run to a few tests.

"Run" may take a list: "Run the full suite and ruff" counts for tests and lint. The list is read item by item and stops at the first item that is neither a gate name nor a command in backticks; "in full" after an item is ignored. Text after `;`, `:` or "then" is never read.

These lines must not match the gate named:

| Line | Must not prove |
|------|----------------|
| "Reflect: update active specs, run the full suite and lint, and run Code Review" | Tests, lint, code review (it does prove Reflect) |
| "Merge feat/x into ... after Code Review passes" | Code review |
| "Update `SKILL.md` to instruct agents to refresh front matter during emergence and Reflect" | Reflect |
| "Document the gates: tests, security review, QA testing and manual verification" | Any gate |
| "Run the script that lists tests, lint and code review" | Any gate |
| "Run a final consistency pass across implementation, tests, and docs" | Tests |
| "Run targeted tests and fix any regressions" | Tests (not the full suite) |
| "Run the tests in tests/test_x.py", "Run the tests on the new resolver" | Tests |
| "Run `ruff check src/ tests/`" | Tests |

**Narrowed test runs.** A colon, bracket or dash after the item is not read for gate names, but it is checked for a limit. A `.py` file, a path other than the test root, a module, a `-k` or `-m` filter, a `test_*` pattern, `pytest` with any argument, "only", "except" or "excluding" means the line does not prove Tests. Text after another item narrows Tests only if it quotes a test command. Lint commands are ignored. `python3 -m unittest discover -s tests/` is the full suite.

**Rationale:** One rule for all gates, with no exceptions to maintain. Lines that bundle gates lose credit, which is the safe direction; the task templates will ask for one gate per line. Rejected: matching after commas and "and" (false done), and gate tags on tasks (no archive has them, and explicit records belong to `quality-gates`).

**Affects:** `task` resolver, task templates, tests

### ADR-4: How evidence combines

**Decision:** Apply the first rule that fits:

1. `BLOCK` gives open. The canon commit gives done. The final PR follows its own table below.
2. No evidence: `no record`.
3. Any unchecked matching task, or a `review.md` with no readable verdict: open.
4. Per-partition gate with a partition not covered: open, naming it.
5. Any skip: skipped.
6. Otherwise done.

**Coverage.** Evidence covers the partition whose name appears in its `##` heading. `## Initiative Boundary` covers the whole build. Any other section covers nothing when partitions are known. A build with no known partitions is one unit, and so is a tweak or bug: its whole file is its branch's section.

**Final PR.** First match wins:

| Evidence | State |
|----------|-------|
| `Merge pull request #N from owner/{final branch}` on the default branch, and this merge brought in the build's archive commit (in its second parent, not its first) | done, with link |
| The same subject, dated between this build's kickoff and archive time, and the archive folder is on the default branch | done, with link |
| Checked task "Open PR: {final branch}", and the archive folder is on the default branch | done |
| `pr_boundaries.initiatives` is false | skipped |
| Archive folder is on the default branch | `no record`: "On master, but no PR is recorded" |
| The same subject dated after kickoff in a live build, a `pr.opened` event for the final branch, any "Open PR" task, or an archive folder not on the default branch | open |
| None of these | `no record` |

With no recorded kickoff date, only the first row can link a PR. A merge that fits no row belongs to another build and is ignored.

**Skips.** After removing only the id comment, an unchecked line ending in a dash and `skipped: reason` is a skip. This is read from the whole line, so it works after a `Done when` clause.

**Outside git.** The final PR is `no record`, or skipped when `pr_boundaries.initiatives` is false. No other row applies.

**Not known yet.** For an archived build in a git repository, two items are marked `pending` and listed in the page's generated line: canon, when the archive folder is not committed and no canon task is checked (state open); and the final PR, when open. For tweaks and bugs, the "Significance Check" line is quoted under canon as context. It sets the state only when it carries the skip marker (canon skipped).

**Rationale:** Commits are facts, while task lines are often left unchecked. Names repeat, so a PR must be tied to this build's own commit or dates. Rejected: the newest PR with a matching name (credits a new build with an old PR), treating unmapped sections as full coverage (credits every partition with one run), and reading uncommitted canon changes as proof (they may never be committed).

**Affects:** `combine`, `final_pr`, `canon_commit`

### ADR-5: Stage rules

**Decision:** Stages, in order:

| Stage | Done when | Started when |
|-------|-----------|--------------|
| Emergence | Kickoff is done | Folder is in `drafts/` |
| Kickoff | `initiative.kicked_off` event, or `created_at` in the registry or archive metadata, or the folder is in `active/` or `archive/` ("date not recorded") | Never |
| Each partition | Merge commit, or `partition.complete` event, or at least one task in its section and all of them checked or skipped | `branch.created` event, registered branch, or any checked task |
| Merges | At least one partition is known and every one has a merge commit | At least one has |
| Review, Canon, Final PR | The matching gate is done | A matching checked task, a `review.md`, a `pr.opened` event for the final branch, or its PR merge |

- Zero tasks or zero partitions is no evidence, never "all done".
- An unchecked task never starts a stage: every new build has unchecked canon and `Open PR` tasks.
- Live builds: started shows as current, otherwise not reached. If nothing is current, the first stage not done becomes current ("next").
- Archived builds: started shows as open, otherwise `no record`. Review, Canon and Final PR show their gate's state, except that an open final PR shows as current, because it normally follows archiving.
- A skipped gate shows its stage as skipped, and a skipped stage is never chosen as current.
- A partition whose tasks are all skipped, with none checked, shows skipped, not done.
- A partition always shows its task count, so "merged, 9 of 10 tasks checked" is visible.
- Tweaks and bugs show their one branch as the partition, with no Merges stage. A done final PR also completes that branch, since the PR merges it after archiving.

A partition merge counts only if it is dated between this build's kickoff and archive time (or after kickoff in a live build), and its subject either names the partition as source and `initiative/{name}` as target, or is a PR merge from that branch. With no kickoff date it does not count.

**Rationale:** Each rule rests on a record. Rejected: testing whether a branch is an ancestor of its parent (true for a new branch with no work), and inferring earlier stages from later ones (hides gaps). Fast-forward and squash merges show as `no record`.

**Affects:** `evaluate_stages`

### ADR-6: The page lives in the initiative folder

**Decision:** Write `{folder}/report.html` and link to documents by relative path. Do not change `archive.py`. The completion steps run `report` again after archiving.

**Rationale:** Links to files in the same folder survive the move. Rejected: `canon/` (links would break on archive, and canon is not written during a build).

**Affects:** `report.py`, `SKILL.md`

## Data Models

```python
@dataclass(frozen=True)
class Evidence:
    state: str                  # done | open | skipped | no record
    text: str                   # shown on the page, unescaped
    source: str                 # e.g. "tasks.md", "commit 1110319"
    covers: tuple[str, ...] = ()  # partitions; WHOLE_BUILD covers all; empty covers none
    decisive: bool = False
    context: bool = False       # quoted only; never sets the state
    started: bool = False       # positive evidence that the stage began
    pending: bool = False       # could not be known yet; listed in the generated line
    url: str | None = None      # pull request link
    line: int | None = None     # task line this evidence quotes

@dataclass(frozen=True)
class Rule:
    kind: str                       # key in RESOLVERS
    patterns: tuple[str, ...] = ()  # gate names, used by "task"
    verbs: tuple[str, ...] = ()     # words that may lead the name
    bare: bool = False              # the name may stand without a verb
    commands: tuple[str, ...] = ()  # backticked commands that name the gate
    joiners: tuple[str, ...] = ("and", "plus", "in", "on", "with", "against")
    narrowable: bool = False        # a path, file or filter makes it a partial run

@dataclass(frozen=True)
class Gate:
    id: str
    label: str
    rules: tuple[Rule, ...]
    per_partition: bool = False

@dataclass(frozen=True)
class Result:                   # used for gates and stages
    label: str
    state: str                  # adds "current" and "not reached" for stages
    evidence: tuple[Evidence, ...]
    id: str = ""
```

`Build` holds the name, kind, location (`draft`, `active`, `archive`), folder, partitions, final branch, parsed tasks, events, registry entry or archive metadata, lifecycle, last matching index entry, merge commits, and a list of records with status `read`, `missing` or `malformed`. Tasks come from `tasks.md`; tweaks and bugs have none, so theirs come from `tweaklet.md` or `buglet.md`.

No stored format changes. `skipped: reason` is ordinary text in an existing task line.

## API & Interface Design

### Command

```
cicadas.py report INITIATIVE [--output PATH]
stdout:  Generated: {path}
exit 0:  page written, including when records are missing or malformed
exit 1:  [ERR]  No draft, active or archived initiative named 'x'.
         [ERR]  Could not write {path}: {reason}
```

`INITIATIVE` is a name, or a full archive folder name to choose an older build with a reused name.

### Finding the folder

First match wins:

1. `active/{name}` if the registry lists it, or if it holds any file besides `events.jsonl`. (`active/headless-default-policy/` in this repository is such a leftover.)
2. `drafts/{name}`
3. The newest `archive/` folder matching `^\d{8}-?\d{6}-(.+)$` with an exactly equal name.

Names are compared with directory listings, so a name containing a path cannot reach other folders.

### Kind and final branch

Kind comes from the file: `tweaklet.md` is a tweak, `buglet.md` a bug; otherwise initiative. Only if there is no spec file at all is the prefix of the registered branch used. The final branch is `tweak/{name}`, `fix/{name}` or `initiative/{name}`.

An initiative's partitions are the union of the `approach.md` partitions block, registered `feat/` branches, and `##` headings in `tasks.md` that contain a `feat/` name. A `## Partition` heading with no `feat/` name counts under its own title.

### Functions

```python
def get_events(initiative, event_type=None, since=None, last=None, folder: Path | None = None) -> list[dict]
def load(name: str, root: Path) -> Build | None
def evaluate_gates(build: Build, gates: tuple[Gate, ...] = GATES) -> list[Result]
def evaluate_stages(build: Build, gates: list[Result]) -> list[Result]
def render(build: Build, gates: list[Result], stages: list[Result], output: Path) -> str
```

`get_events` with `folder` reads that folder's `events.jsonl`; without it the lookup is unchanged. It also stops crashing on bad input: invalid UTF-8 is replaced, lines that are not objects are skipped, and a timestamp that is not a string sorts first.

`load` finds a malformed log itself: it reads the file as strict UTF-8 and compares the number of non-empty lines with the number of events returned. The page then says, for example, "2 lines could not be read".

### Older archives

| Missing | Page shows |
|---------|-----------|
| `events.jsonl` | Partitions rely on tasks and merge commits; kickoff uses metadata or location |
| `.cicadas_metadata.json` | Kickoff date from the event, else "date not recorded"; without a date, partition merges are not counted |
| `lifecycle.json` | "PR boundaries not recorded"; the final PR still uses git |
| `review.md` | Code review relies on task lines, else `no record` |
| Any known partition | Merges shows `no record`; per-partition gates treat the build as one unit |
| `index.json` entry | No summary line; the registry or metadata intent is used if present |
| Every spec file (`worktree-ergonomics`) | Page with events and git evidence only |

### Links

Documents are a data table (file name, label) in the order of requirement 2; only existing files are listed. The output path and the folder are both resolved first (`/tmp` is a symlink on macOS); hrefs are then relative and percent-encoded. A PR link is built as `https://{host}/{owner}/{repo}/pull/{N}` from the parsed `origin` address; user names and tokens in that address are dropped.

### Backward Compatibility

Additive. Existing `get-events` arguments and output are unchanged.

## Implementation Patterns & Conventions

- Type hints on signatures and variables, imports at the top, `snake_case`.
- Read files through one helper that returns the text or `None` and records `read`, `missing` or `malformed`. JSON of the wrong shape counts as malformed.
- Git runs through one read-only helper that returns `None` on any failure.
- Escape at output through one `esc()` helper; model values stay raw.

### Testing Pattern

Real folders and git repositories through `CicadasTest`, no mocks. One test class per case in the source, plus the lines in ADR-3 and a run over this repository's archives.

## Security & Performance

| Concern | Mitigation |
|---------|-----------|
| HTML injection from tasks, events, commits | `html.escape` with quotes on every value; policy meta tag that blocks scripts and remote content |
| Token in the `origin` address | Only host, owner and repository are used |
| Path traversal in the name | Exact match against directory listings |
| Git cost | A handful of read-only calls; listing all merges here takes about 0.02 s |

Git evidence reads the default branch both locally and on `origin`, because the local copy may be behind.

## Implementation Sequence

1. **Records** *(blocking)*: `get_events` folder argument, folder lookup, `load`.
2. **Rules** *(depends on 1)*: gate table, resolvers, `combine`, stages.
3. **Page and command** *(depends on 2)*: `render`, `main`, registration.
4. **Instructions and docs** *(depends on 3)*: `SKILL.md`, task templates, docs, release notes.

**Known implementation risks:**
- Until PR 30 lands, `tests/test_headless_skill.py` rejects any `SKILL.md` wording change. Merge `master` with PR 30 before Partition 2.
