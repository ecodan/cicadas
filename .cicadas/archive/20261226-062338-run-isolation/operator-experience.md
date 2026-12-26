---
summary: "Headless commands return a workspace path and absolute paths into it. status lists every linked worktree with owner, branch, merge state, dirtiness and age. cleanup-worktree says why a worktree is stale and what blocks removal. archive lists what is left to clean up."
phase: "ux"
when_to_load:
  - "When implementing or reviewing headless output, status, cleanup-worktree or archive messages."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/status.py"
  - "src/cicadas/scripts/cleanup_worktree.py"
  - "src/cicadas/headless/HEADLESS.md"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Operator Goals and Constraints"
---

# Operator Experience: run-isolation

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** Work in a checkout while a headless run proceeds, and know which worktrees can go.

**Constraints:**
- No new commands or flags. Exit codes do not change.
- `--json` still prints exactly one object on stdout.
- Output is the same for every agent harness.

## Affected Surfaces

"Workspace" means the linked worktree that a commit-enabled run uses.

| Surface | Input | Output | Failure |
|---------|-------|--------|---------|
| `headless start` | Name; presets in the current checkout | Adds `workspace` (absolute path). Prints the base used, and that the original draft folder is now an unused copy | `no_base`, `branch_exists`, `name_in_use` or `git_failed`, exit 1. Invalid presets fail before anything is created |
| Other `headless` commands | Name; run from any checkout | Same payload plus `workspace`; paths into the workspace are absolute | `wrong_branch`, exit 1, if an unfinished run's workspace is on another branch |
| `status` | None | `Worktrees` section covers every linked worktree | A worktree git cannot read shows `[unknown]`; the command still succeeds |
| `cleanup-worktree` (no names) | Optional `--yes`, as today | One `[STALE]` line per flagged worktree with reasons and `removable` or `blocked: ...` | An invalid `worktree_stale_days` prints `[WARN]` and uses 14 |
| `cleanup-worktree NAME` / `--initiative` | As today | As today; also finds feature branches from owner records and notes ignored files in the dry run | Existing `[SKIP]` lines, plus one when run from the worktree being removed. If git keeps the branch, `[WARN]` with the next step, exit 1 |
| `headless decide` | As today | As today; overlap covers every worktree | An unreadable or missing worktree registry escalates, exit 10, with the path and the fix. The fix helps later runs; this one still needs an approver |
| `archive` | As today | Lists the remaining worktrees and one cleanup command | Unchanged |
| `branch` | As today | Unchanged. If the initiative is only known in a workspace, prints where to run it to use the partition plan | In that case, stops before the checkout if `registry.json` here is modified, untracked or ignored |
| `.cicadas/config.json` | `worktree_stale_days`: whole number, 1 or more | Default 14 | See `cleanup-worktree` |

## Operator Flows

### Flow 1: Run headlessly while working on something else

1. The orchestrator writes requirements and presets in `.cicadas/drafts/{name}/`, then runs `headless start`.
2. Cicadas creates the workspace on `initiative/{name}` and returns its path.
3. Agents write to the returned paths and run `next`, `check` and `decide` from any checkout. Feedback and answers go in the run folder inside the workspace. Other commands that take the initiative's name (`get-events`, `emit-event`, `create-lifecycle`) must be run inside the workspace; elsewhere they see only the old copy.
4. After kickoff the workspace stays. Start features there: `cicadas branch feat/x --initiative {name} ...`.
5. For a tweak or bug, add `--from initiative/{name}`, because those branches otherwise start from the default branch, which does not have the specs.

**Restart:** After an abandoned run, edit the requirements in the workspace, then run `start --restart`. It uses the workspace's copy and prints its path. To start from the original folder instead, delete the workspace and branch first.

**Alternate path:** With `commit=false` there is no workspace and everything happens in the current checkout.

### Flow 2: Decide which worktrees can go

1. Run `status` or `cleanup-worktree` in any checkout.
2. Read the owner, the reasons and the blockers.
3. Run `cleanup-worktree BRANCH --yes` for those marked `removable`.

**Alternate path:** A blocked worktree stays until the person resolves the blocker. An abandoned, unmerged run is removed with git by hand.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Owned** | Cicadas created it | `initiative/a  →  /path  owner: a  [merged] [clean]  age 12d, last commit 3d` |
| **Unowned** | No owner known | `foo  →  /path  owner: none  [not merged] [dirty]  last commit 20d` |
| **Missing** | Directory is gone | `[MISSING]`, as today |
| **Stale, safe** | Flagged, no blockers | `[STALE] merged, archived: /path (feat/a, owner: a) removable` |
| **Stale, blocked** | Flagged, has blockers | `[STALE] inactive 20d: /path (feat/b, owner: b) blocked: not merged into initiative/b` |
| **New** | No commits of its own | `[no commits yet]` in place of `[merged]` |
| **Merge unknown** | No ref for the default branch | `[merge unknown]` in place of `[merged]`; removal is blocked |
| **Skipped in overlap** | A branch registered only elsewhere is not found locally or on origin | `decide` warning `module_overlap`: `skipped feat/x (registered in /path): ...` |
| **Ignored files** | Dry run of a named branch | `[NOTE] ignored files would be deleted too: .env, .venv/, data/` |
| **Branch kept** | Merged on origin, local default behind | `[WARN] feat/a: worktree removed, branch kept; update your local master, then run git branch -d feat/a` |
| **Stale, initiative done** | Initiative merged, this branch not | `[STALE] initiative merged: /path (feat/c, owner: a) blocked: feat/c is not merged into initiative/a` |
| **Nothing stale** | No flags | No `[STALE]` lines, as today |
| **Leftovers** | After `archive` | `[INFO] Worktrees left for a: /path (feat/a). After the merge: cicadas.py cleanup-worktree feat/a --yes` |

## Copy and Message Guidelines

- Always show a full path and a branch name.
- Say `owner: none`, never "abandoned": Cicadas does not know why an unowned worktree exists.
- Every error states the fix, using the existing `fix:` line.
- `[merged]` uses the last fetched state of origin, so the existing `git fetch` tip is enough; no local pull is needed.

## Accessibility and Readability

- **Terminal readability:** Plain text, no meaning carried by colour, one worktree per line.
- **Screen reader / editor readability:** States are words in brackets.
- **Machine readability:** Headless JSON changes only by the added `workspace` key and absolute paths. The `status` text is not a stable format.
