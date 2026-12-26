---
summary: "The agent invokes cicadas-pr-prep before open-pr and uses one bundled script, pr_prep.py, with six commands: check, gate, coverage, record, verdict and page. Output is plain tagged lines plus --json; evidence lives in a self-ignoring .pr-prep folder. install-skill prints one row per skill and doctor gains a missing state."
phase: "ux"
when_to_load:
  - "When implementing or reviewing script commands, output, exit codes, installer reporting or instruction pointers."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/companions/cicadas-pr-prep"
  - "src/cicadas/scripts/install_skill.py"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Operator Goals and Constraints"
---

# Operator Experience: PR Prep Skill

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** Know whether a branch is ready for a PR, and open it with a description a reviewer can trust.

**Constraints:**
- One agent working in sequence can do everything.
- The script never commits, pushes, fetches or rewrites history.
- Evidence never shows up in `git status`.
- Advisory: skipping the skill does not stop `open-pr`.

## Affected Surfaces

`S` is `python3 {skill-dir}/scripts/pr_prep.py`. All commands accept `--json` and `--base REF`. Exit codes: 0 good result, 1 bad result, 2 could not evaluate (usage, git or input error, with a reason on stderr).

| Surface | Input | Output | Failure |
|---------|-------|--------|---------|
| `S check [--base REF]` | Current branch | Branch, base, commits, hygiene and Cicadas findings, and the ids that still need a recorded result | 1 when a blocker exists; 2 on detached HEAD or unknown base |
| `S gate NAME --source FILE --run "CMD" [--setup "CMD"] [--timeout SEC]` | One command from the repository | Result, output tail, and attribution if it failed | 1 when the gate fails or times out; 2 when `--source` is not a file |
| `S gate NAME --source FILE --not-run REASON` | Why it cannot run | `NOT RUN` row | 2 without a reason, or when the gate already failed or timed out on this commit |
| `S coverage --report FILE` | LCOV or Cobertura XML | Covered and total changed lines, uncovered lines by file, files not measured | 1 when recorded as NOT RUN; 2 for an unreadable report |
| `S record --from FILE` | JSON with title, risks and judged results | Count recorded | 2 on an unknown id, bad status or missing evidence; nothing is written |
| `S verdict` | Collected evidence | Verdict, blockers, notes, and `cicadas open-pr --base TARGET --title ... --body-file ...`; writes `evidence.md` | 1 for NOT READY |
| `S page` | Current verdict and `description.md` | Path of `page.html` | 1 with the reason when it declines |
| `install-skill` results | Existing flags | One row per skill per folder; JSON rows gain `skill` | Unchanged |
| `install-skill --force [SKILL]` | Optional skill name | Without a name, only a foreign `cicadas` folder is replaced; a foreign companion folder is `skipped` and the message gives `--force cicadas-pr-prep` | 1 for an unknown name, before anything is written |
| `install-skill --doctor` | Existing flags | New state `missing` with a fix command; from an installed copy the fix says to run it from the package or a checkout | Counts as a problem for `--strict` |
| `install.sh` | Existing flags | Also links companions | Skips, with a message, a folder or link at that name that it did not create |
| `SKILL.md`, `implementation.md` | | Pointer before each PR step | |

## Operator Flows

### Flow 1: Prepare a branch

1. Fetch the base, then run `check`. Fix or report blockers.
2. Read CI configuration, project files and agent instructions; run each gate with `gate`.
3. If the project produces a coverage report, run `coverage`.
4. Judge acceptance criteria, Reflect, docs and QA against the code; save them with `record`.
5. Run `verdict`. It prints the result and the next command.
6. Write `description.md` from the repository's template or the default shape, including `evidence.md`.
7. Optionally run `page`. Then hand over to `open-pr`.

**Alternate path:** Fixing something creates a commit, so earlier evidence no longer counts. `verdict` names what to run again.

### Flow 2: Clean up foreign commits

1. `check` lists the commits.
2. The agent shows a proposal: which commits to drop or squash, the exact commands, a backup branch, and whether a force push would follow.
3. Only after a person approves that proposal does the agent run it, then start again at `check`.

**Alternate path:** No person is present. The agent leaves history alone and reports the proposal with NOT READY.

### Flow 3: Someone with only the main skill

1. After upgrading, `install-skill --doctor` shows the main skill as `outdated` and the companion as `missing`.
2. `install-skill --agent NAME --update` updates one and installs the other.

**Alternate path:** The harness does not list the companion. The main skill gives its path in the source tree, or says to continue without it and tell the Builder.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Start** | `check` | `Branch feat/x against origin/initiative/y (12 commits)` |
| **Progress** | `gate` with a failure | `[WARN] tests failed (exit 1); running at the merge base` |
| **Success** | No blocker or note | `READY` and the `open-pr` command |
| **Warning** | Only notes | `READY WITH NOTES`, each note, and the `open-pr` command |
| **Error** | Any blocker | `NOT READY`, then one line per blocker with what to do |
| **No spec** | Branch has no initiative | `[WARN] No Cicadas initiative: there was no spec to check against` |

## Copy and Message Guidelines

- `PASS` only for something the script saw succeed. Use `NOT RUN` and `NOT VERIFIED` for what is missing, and `MET` or `NOT MET` for what the agent judged.
- Every blocker names the thing and the next action: `[BLOCK] commit 1a2b3c4 touches .cicadas/active/other/ (work of another initiative)`.
- State what coverage means beside the number: "of the executable lines this branch added or changed".
- The description uses plain sentences, no praise and no retelling of the diff.

## Accessibility and Readability

- **Terminal readability:** Text tags, no reliance on color. Gate output shows the last 40 lines; the full log path is printed.
- **Screen reader / editor readability:** The page uses real headings and tables; statuses are words.
- **Machine readability:** `--json` prints one object on stdout; on exit 2 it is `{"error": "..."}`.
