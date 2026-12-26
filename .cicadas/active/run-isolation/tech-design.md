---
summary: "A commit-enabled headless run gets a linked worktree on initiative/{name}, created at start from the default branch. The headless entry point changes directory into it, so the existing driver, commit and kickoff code runs there unchanged. Each worktree Cicadas creates gets one owner file inside git's own per-worktree directory, which git deletes with the worktree. One rule decides which ref is the default branch, and module overlap reads every worktree's registry."
phase: "tech"
when_to_load:
  - "When implementing or reviewing run-isolation."
  - "When checking whether changes still conform to the agreed technical approach."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/worktrees.py"
  - "src/cicadas/scripts/headless_workspace.py"
  - "src/cicadas/scripts/cleanup_worktree.py"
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

# Tech Design: run-isolation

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

**Summary:** `get_project_root()` searches upward from the current directory, and all run state, commits and kickoff follow from it. Running the headless code from inside another worktree therefore isolates it completely. The change is to create that worktree at `start` and enter it on each later command.

This was tested with the current code: a full run from `start` to kickoff, executed inside a linked worktree while an unrelated branch had staged, unstaged and untracked changes, left that branch, its index and its status identical. `initiative/{name}` held the specs and the registry entry.

### Cross-Cutting Concerns

1. **Calling checkout versus workspace** — run files, commits and kickoff use the workspace. The policy, the presets at the first `start` and relative paths use the calling checkout. Module overlap uses every worktree.
2. **One JSON object on stdout** — `git worktree add` and `git push -u` both write to stdout, so new git calls capture their output.

### Brownfield Notes

- Unchanged: the `run.json` schema, exit codes, interactive kickoff and the removal rules.
- `registry.json`, drafts and active specs stay per checkout. The approved versions reach others through `initiative/{name}`.

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python, standard library only | Constraint |
| **Version control** | git 2.5 or later | See ADR-5 |
| **Testing** | `unittest` style with real repositories | Project convention |

**New dependencies introduced:**
- none

## Project / Module Structure

```
src/cicadas/scripts/
├── worktrees.py            # [NEW] list worktrees, owner records, has_landed
├── headless_workspace.py   # [NEW] find, create and enter a run's workspace
├── utils.py                # default_ref; create_worktree records the owner
├── kickoff.py              # branch_ready parameter; passes the initiative as owner
├── branch.py               # passes the owner; checks and re-reads the registry around a checkout
├── cleanup_worktree.py     # worktree report, stale reasons, owner-aware targets
├── status.py               # prints the report
├── archive.py              # lists leftover worktrees
├── headless.py             # enters the workspace around each handler
├── headless_common.py      # rel() relative to the calling checkout; adds workspace
├── headless_config.py      # policy path from the calling checkout
├── headless_driver.py      # start creates the workspace
├── headless_review.py      # combined registry, kick, stored feedback paths
└── review_policy.py        # unreadable registries count as module_overlap
```

## Architecture Decisions (ADRs)

### ADR-1: A linked worktree per run, not a private index

**Decision:** Each commit-enabled run works in a linked worktree on `initiative/{name}`, at the usual `worktree_path`.

**Rationale:** Both options were tried in a temporary repository.

| | Private index (`GIT_INDEX_FILE`, `commit-tree`, `update-ref`) | Linked worktree |
|---|---|---|
| Person's branch and index | Unchanged | Unchanged |
| Specs after kickoff | Untracked in the person's checkout | Only on the initiative branch |
| `git checkout -b feat/a initiative/x` in that checkout | Fails: "untracked working tree files would be overwritten", even when contents are identical. An edited `registry.json` fails too | Works; staged and unstaged changes carry over |
| Code needed | A second commit path, a kickoff that builds trees, and clean-up of the checkout | Create and enter a directory |

The cost is a full extra checkout. A separate `headless/{name}` branch was rejected because it would need another merge at kickoff.

**Affects:** `headless_workspace.py`, `headless.py`

### ADR-2: Change directory once, at the entry point

**Decision:** `headless.main` enters the workspace before calling a handler and restores the directory in `finally`.

**Rationale:** Existing code then works unmodified, including `git_commit_step`. Passing a root argument through every function was rejected as a large edit with many places to miss one.

**Affects:** all headless commands

### ADR-3: The default branch has a name and a merge ref

**Decision:** Two separate values.

- *Name:* `get_default_branch()`, as today. The guard "refusing to clean up the default branch" compares with it, and a worktree on that branch is never flagged.
- *Merge ref:* `default_ref()` returns the local default branch if it contains everything in `origin/{default}`, or if that ref does not exist; otherwise `origin/{default}`. Workspace creation and every "merged" check use it.

**Rationale:** Pull requests are merged on the remote and `git fetch` does not move the local branch, so the local one alone reports finished work as unmerged. Using one value for both jobs was rejected: with `origin/master` as the target, a test showed that the guard lets `master` be deleted.

**Edge cases for a new workspace:**

| Case | Result |
|------|--------|
| Local and origin have diverged | Origin, with a warning |
| An `origin` remote exists, but neither ref does | `no_base`; suggests `git remote set-head origin -a` |
| No `origin`, and no local default branch | `HEAD`, with a warning |
| No commits | `no_base` |

The fix printed for `no_base` with an `origin` is `git fetch origin`, then `git remote set-head origin -a` (`set-head` alone fails when nothing was fetched), or push the default branch to an empty origin, or `commit=false`.

`start` always prints the base it used. `default_ref()` returns nothing in the last three cases, and reports then show `[merge unknown]` and are blocked. The branch is created with `--no-track`, so that `origin/{default}` does not become its upstream and break the "unpushed" check.

**Removal when only origin has the merge:** the worktree is removed. `git branch -d` may still refuse; the branch is then kept, and the command exits 1 as today and says to update the local default branch and try again. `-D` is never used.

**Affects:** `utils.py`, `headless_workspace.py`, `cleanup_worktree.py`, `status.py`

### ADR-4: Copy the drafts, then mark the workspace ready

**Decision:** A new workspace is recorded with `"run_ready": false`. The draft folder (without `run.lock`) is copied into the workspace. Requirements and reference files outside it are copied to `source/<path>` inside the run folder, and the workspace's presets and `run.json` point there. Only then does the owner record get `"run_ready": true`. With an explicit `false`, the next attempt deletes the workspace's draft folder and copies again. A worktree whose record has no `run_ready` at all (for example from `kickoff --worktree`) is never copied into: the run stops with `branch_exists`, so no interactive drafts are deleted. The original is never changed.

**Rationale:** Input files may be uncommitted, so they would not exist in the workspace. Finding a `run.json` proves nothing, because the default branch may contain an old one. Moving the folder was rejected because it would delete files from the person's checkout.

**Affects:** `headless_workspace.py`, `headless_driver.py`

### ADR-5: One owner file per worktree, in git's own directory

**Decision:** The owner is stored as `cicadas-owner.json` in the worktree's admin directory (`<common git dir>/worktrees/<id>/`).

**Rationale:** Each file has one writer, so concurrent creation cannot lose a record and needs no lock. Tests showed that the file survives `git gc`, `git worktree prune` and `git worktree move`, never appears in `git status`, and is deleted by `git worktree remove` or when a missing worktree is pruned. A single shared JSON file was rejected: it needs locking and its own clean-up.

`git worktree list` needs git 2.7. When it fails, `list_worktrees` reads `gitdir` and `locked` in the admin directories and gets the branch with `git --git-dir=<admin> symbolic-ref`.

**Affects:** `worktrees.py`, `utils.py`

### ADR-6: Old runs are copied into a workspace

**Decision:** If a commit-enabled, unfinished run exists only in the calling checkout, the first writing command (`check`, `scope`, `decide`, `escalate`, `approve`, `resume`) creates a workspace from it, using the copy step in ADR-4.

**Rationale:** This meets both FR-1 and FR-4 with the function `start` already needs. Finishing in place was rejected because its commits would still land on the person's branch. Commits already made there are not moved.

**Affects:** `headless.py`, `headless_workspace.py`

### ADR-7: Keep the workspace after kickoff

**Decision:** Kickoff does not remove the workspace, and its path is not written to `registry.json`.

**Rationale:** `verify` and the first feature need it, and `cleanup-worktree` handles it after the merge. Committing an absolute path would be wrong for other machines. It would also make `archive`, which runs in the workspace, remove its own directory; git allows that.

**Affects:** `headless_review.py`, `kickoff.py`

### ADR-8: Overlap looks at every worktree

**Decision:** `decide` combines the registries on disk of all worktrees, owned or not. A branch listed in several registries gets the union of their module lists. Entries in the calling checkout always count. An entry found only elsewhere is skipped if its branch no longer exists, locally or on origin, or if `has_landed` says it is merged into `default_ref()`, but never while the branch is checked out in a worktree with uncommitted changes (or one git cannot read). An entry skipped because the branch is missing is reported as a `module_overlap` warning, since it may only never have been fetched or pushed. If a registry cannot be read, or a worktree's directory is missing, the run escalates (exit 10) with the hard reason `module_overlap`. The detail names the worktree and the fix:

- Broken file: repair it.
- Missing directory: restore it, or run `git worktree unlock PATH` if it is locked and then `git worktree prune` (tested: `prune` alone keeps a locked entry).

These fixes help later runs. The run that escalated has `escalated_once` and still needs an approver, who can approve it as it is; the printed detail says so. A worktree without a registry file adds nothing.

**Rationale:** Features are now registered in workspaces, so one checkout no longer shows all active work. Failing with exit 1 was rejected because one unrelated worktree would stop every run.

**Affects:** `headless_workspace.py`, `headless_review.py`, `review_policy.py`

### ADR-9: A branch without its own commits is not merged

**Decision:** `has_landed(branch, target)` is true if the branch tip is contained in the target, unless the branch has no work of its own. With the creation entry still in the reflog, it has no work if its tip is still the creation commit, or if every later entry only caught it up: `rebase`, or `merge`, `pull` or `reset` naming the target or the default branch (a bare `pull` counts when its upstream is one of those). Any other entry is work, including a merge or fast-forward of a task branch and a pull of the branch's own upstream. Such a branch is shown as `[no commits yet]`, and never as merged or removable. Naming it in `cleanup-worktree` works as today.

**Rationale:** A fix branch started from an outdated local default is contained in `origin/{default}` before any work is done. Today's check only catches a tip equal to the target. Work also arrives by fast-forward or `pull`, so a list of commit entries alone would never call such a feature merged (review finding S1). Reflogs are shared by all worktrees. Without the creation entry (expired or disabled reflog, or a branch only on origin), containment decides, except that a tip equal to the target's does not count. Work committed only in another clone is shown as `[no commits yet]`, which errs on the safe side.

**Affects:** `worktrees.py`, `cleanup_worktree.py`, `headless_workspace.py`

## Data Models

### New Models

`<common git dir>/worktrees/<id>/cicadas-owner.json`:

```json
{"schema_version": 1, "initiative": "run-isolation", "branch": "initiative/run-isolation", "created_at": "2026-12-26T05:26:39Z", "run_ready": true}
```

- `initiative` is null for a standalone fix, tweak or skill branch.
- `run_ready` is only present on a headless workspace: `false` while the copy is unfinished, `true` after.
- The path is not stored, since worktrees can move.
- A missing or unreadable file means unowned. For worktrees made before this change, a matching `worktree_path` in the current checkout's registry also counts as an owner.

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| `run.json` | None to the schema. Source and reference paths may start with `source/` | No |
| In-flight runs in the old location | Copied to a workspace at the next writing command (ADR-6) | Yes, automatic; the original is not changed |
| `.cicadas/config.json` | Optional `worktree_stale_days`, default 14 | No |

## API & Interface Design

### New Endpoints / Commands

No new commands or flags. `operator-experience.md` defines the output.

| Error code | When | Fix shown |
|------------|------|-----------|
| `no_base` | No base for the workspace (ADR-3) | `git remote set-head origin -a`, or make a first commit |
| `branch_exists` | `initiative/{name}` exists, has no workspace, is not checked out here, and its tip is not the base commit | Restore it with `git worktree add` and run the commands inside it, or delete the branch |
| `wrong_branch` | The workspace of an unfinished run is on another branch | Check out `initiative/{name}` there |
| `git_failed` | Any git call fails, for example because the target directory exists | git's own message |
| `name_in_use` | The base already has `active/{name}` or a registry entry for it; checked before anything is created | Use another name, or archive that initiative |

All exit 1. If creating the worktree fails, the branch just created is deleted; it has no commits of its own.

### Interface Contracts

```python
# worktrees.py
def list_worktrees(root: Path) -> list[dict[str, Any]]: ...   # main worktree first; linked entries carry "owner", also when the directory is gone
def write_owner(worktree: Path, branch: str, initiative: str | None, run_ready: bool | None = None) -> bool: ...   # temp file + os.replace; None omits run_ready
def read_owner(worktree: Path) -> dict[str, Any] | None: ...  # never raises
def has_landed(root: Path, branch: str, target: str) -> bool: ...   # ADR-9

# utils.py
def default_ref(root: Path) -> str | None: ...  # ADR-3
def create_worktree(repo_root: Path, branch_name: str, worktree_dir: Path, initiative: str | None = None, run_ready: bool | None = None) -> Path: ...

# kickoff.py: branch_ready=True skips creating and pushing the branch, and creating a worktree
def kickoff(name, intent, owner="unknown", force_worktree=False, branch_ready=False): ...

# cleanup_worktree.py
def worktree_report(root: Path, registry: dict[str, Any], default_branch: str, merge_ref: str | None, stale_days: int) -> list[WorktreeInfo]: ...

# headless_workspace.py
def find(name: str) -> Path | None: ...
def create(name: str) -> Path: ...              # branch, worktree, copy, mark ready; redoes an unfinished copy
def entered(args: argparse.Namespace) -> Iterator[None]: ...   # context manager used by headless.main
def caller_root() -> Path: ...                  # the checkout where the command was run
def active_registry() -> tuple[dict[str, Any], list[str], list[str]]: ...   # combined registry, unreadable worktrees, skipped entries (ADR-8)
```

`caller_root()` and `resolve_source()` live in `headless_common.py`, so `headless_config.py` and the workspace can use them without an import cycle.

**Finding the workspace.** It is the worktree whose owner record names `initiative/{name}` and has `run_ready`. If the calling checkout is itself on `initiative/{name}`, the command stays there. If nothing is found, it also stays there, which covers `commit=false`, a folder without git, and `start`.

**Start.** `cmd_start` first checks presets, any existing run and the source in the calling checkout, without writing there. It then calls `create`, enters the workspace, takes the run lock there and continues as today. No `run.lock` is created in the calling checkout.

**Restart.** `start --restart` with an existing workspace uses only the workspace: its requirements, its presets and its base. It prints the requirements path it used. To start over from the original folder or a newer base, delete the workspace and its branch first.

**Kick.** On `initiative/{name}` with commits enabled, `kick` calls `kickoff(..., branch_ready=True)`, commits, then pushes; a failed push is a warning, as today. Otherwise it runs as today.

**Calling-checkout reads.** `policy_path()` uses `caller_root()`. A reference that is not an existing file is returned as given. `rel()` returns paths relative to `caller_root()`, else absolute. Feedback paths stored in `run.json` stay relative to the repository.

**Branch.** If the initiative is missing from the current registry but an owner record names its workspace, `branch.py` prints that path, since the partition plan is there. In that case, if the checkout's `registry.json` is modified, untracked or ignored, it stops before the checkout and says to run the command in the workspace. Otherwise git would refuse, or would silently replace an ignored file. After a plain checkout it re-reads `registry.json` before checking overlaps and registering.

**Report rules.**
- *Owner:* the record, else the registry fallback.
- *Merge target:* the initiative branch for a feature if it exists, otherwise `default_ref()`. The initiative comes from the registry or the owner record.
- *merged:* `has_landed` for the worktree's branch and its target. This is what `status` shows.
- *initiative merged:* a separate stale reason, used when the owner's `initiative/{name}` is merged into `default_ref()` but the worktree's own branch is not merged.
- *archived:* `.cicadas/archive/{timestamp}-{name}` with a timestamp no older than `created_at`, in the current checkout or, via `git ls-tree`, on `default_ref()` or the initiative branch.
- *inactive:* the later of `created_at` and the last commit is more than `worktree_stale_days` ago.
- *blocked:* the problems `plan_branch` already reports, plus "run this from another checkout" when the worktree is the current one and "git cannot read worktree" when `git status` fails in it. `removable` needs *merged* and no problems. A missing worktree is `removable` by `git worktree prune` unless locked.
- *ignored files:* a note in the dry run, never a blocker. It comes from `git status --ignored`, which names files such as `.env` and shows an ignored folder as one entry; after ten entries it prints `+N more`.
- Archived and inactive need an owner. Detached worktrees show `(detached)` and are always blocked.

### Backward Compatibility

- `status` also uses `default_ref()` and `has_landed` for its lifecycle lines, so both sections agree.
- `find_stale` is replaced by `worktree_report`; `status.py` is its only other caller.
- Consumers that assumed run files are in `.cicadas/drafts/{name}` of the starting checkout must use the returned paths. `commit=false` keeps the old location.
- `evals/headless/tools/run_decide.py` and `run_scenario.py` make that assumption and run with commits enabled, so they set `commit=false`. The test suite runs `run_decide.py`.

## Implementation Patterns & Conventions

### Naming Conventions

Follow the existing scripts: snake_case functions, type hints on signatures and variables, imports at the top.

### Error Handling Pattern

```python
raise HeadlessError("no_base", "the repository has no commits", "make a first commit, or configure commit=false")
```

- Failing to write an owner record is a warning for ordinary worktrees, which are then unowned (the safe side). For a headless workspace it is an error.
- Failing to create a workspace stops the command. It never falls back to committing on the person's branch.

### Testing Pattern

```python
before = snapshot(self.root)   # HEAD, ls-files -s, status --porcelain, file contents
run_to_kickoff("demo")
self.assertEqual(snapshot(self.root), before)
```

**Mocking strategy:** No git mocks. Old git is simulated by a wrapper script on `PATH`; commit ages by `GIT_COMMITTER_DATE`.

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Isolation bypasses a stricter uncommitted policy | The policy comes from the calling checkout |
| Isolation hides active work from the overlap trigger | Every worktree's registry is read, and an unreadable one escalates |
| Losing someone's work | Nothing is forced; the original drafts are never edited or deleted; unowned worktrees are never removed automatically |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| Extra checkout | One per run | `commit=false` avoids it |
| `status` with many worktrees | A few git calls each | No network access |

### Observability

`workspace` in headless JSON; owner and reasons in `status` and `cleanup-worktree`.

## Implementation Sequence

1. **Owner records** *(blocking)* — `worktrees.py`, and the changes to `utils.py`, `kickoff.py` and `branch.py`.
2. **Reporting** *(depends on 1)* — `cleanup_worktree.py`, `status.py`, `archive.py`.
3. **Workspace** *(depends on 1)* — `headless_workspace.py` and the headless modules.

**Parallel work opportunities:** 2 and 3 share no files.

**Known implementation risks:**
- Lazy imports run after the directory change. This works because Python puts an absolute script path on `sys.path`; a test should start the CLI by relative path.
