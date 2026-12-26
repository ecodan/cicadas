---
summary: "Headless step commits land on whatever branch is checked out, and worktrees cannot be traced outside the checkout that made them. Commit-enabled runs move to their own linked worktree on initiative/{name}, and every Cicadas worktree gets an owner record in the shared git directory that status, cleanup-worktree and archive can read from any checkout."
phase: "clarify"
when_to_load:
  - "When defining or reviewing the goals, scope, acceptance criteria and risks of run-isolation."
  - "When downstream specs need the approved problem statement."
depends_on:
  - "requirements.md"
modules:
  - "src/cicadas/scripts"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  users_operators: "## Users and Operators Affected"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
  open_questions: "## Open Questions"
next_section: "Problem Statement"
---

# Technical Brief: run-isolation

## Progress

- [x] Problem Statement
- [x] Goals and Non-Goals
- [x] Affected Modules
- [x] Users and Operators Affected
- [x] Success Criteria
- [x] Functional Requirements and Acceptance Criteria
- [x] Risks and Rollback
- [x] Observability and Testing Expectations
- [x] Open Questions

## Problem Statement

1. `git_commit_step` commits to the branch that is checked out. Commits from a real run landed on unrelated feature branches.
2. `kickoff` creates `initiative/{name}` before the final `kicked_off` commit is made, so the initiative branch lacks the promoted specs and the registry entry.
3. `branch` reads `registry.json` before it checks out the new branch and saves that old copy afterwards. Started from an unrelated branch, this drops the initiative from the registry.
4. Worktree ownership exists only in the registry of one checkout. Elsewhere, finished worktrees look the same as abandoned work.

## Goals and Non-Goals

### Goals

- A commit-enabled headless run never changes the person's branch, index or unrelated files.
- Any checkout can say what each worktree is for and whether it is safe to remove.

### Non-Goals

- Deleting remote branches.
- Several drafting agents working on one initiative at once.
- Moving existing worktrees or changing the default worktree location.
- Changing interactive mode or the rules for removing a worktree.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/worktrees.py` | Add | Lists worktrees; reads and writes owner records |
| `src/cicadas/scripts/utils.py`, `kickoff.py`, `branch.py` | Modify | Record the owner; one rule for the default merge ref; keep the registry correct after a checkout |
| `src/cicadas/scripts/cleanup_worktree.py`, `status.py`, `archive.py` | Modify | Report from owner records |
| `src/cicadas/scripts/headless_workspace.py` | Add | Finds or creates the run's worktree |
| `src/cicadas/scripts/headless.py`, `headless_common.py`, `headless_config.py`, `headless_driver.py`, `headless_review.py`, `review_policy.py` | Modify | Run inside that worktree |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Person using the checkout | Can keep working on another branch during a run |
| Orchestrator and headless agents | Must use the paths that commands return; run files are no longer in the starting checkout |
| Maintainer | Sees the owner and state of every worktree from any checkout |

## Success Criteria

- A run goes from `start` to kickoff while an unrelated branch has staged and unstaged changes. That branch, its index and its files are identical afterwards.
- A worktree created from one checkout shows its owner in another.
- Stale, unmerged, dirty and unowned worktrees are each reported correctly.
- The full test suite passes.

## Functional Requirements and Acceptance Criteria

### FR-1: Isolated commits

- **Requirement:** With commits enabled, step commits, including the kickoff commit, go to `initiative/{name}` and never to an unrelated checked-out branch (source 1).
- **Acceptance criteria:**
  - After a full run from branch `other`, every `headless({name})` commit is on `initiative/{name}` and none is on `other`.
  - If `initiative/{name}` is already checked out where the command is run, the run works in place.

### FR-2: Untouched checkout

- **Requirement:** `start` through kickoff leaves the person's branch, index and unrelated uncommitted files unchanged (source 2).
- **Acceptance criteria:**
  - `HEAD`, `git ls-files -s`, `git status --porcelain` and file contents match before and after, with staged, unstaged and untracked changes present. The run's own draft folder is included: nothing in it changes either.
  - Staged changes in the person's checkout do not cause a `git_dirty` error.

### FR-3: Complete initiative branch

- **Requirement:** After kickoff, `initiative/{name}` holds the approved specs and the registry entry, and a feature branch can start from it (source 3).
- **Acceptance criteria:**
  - The branch tip contains `.cicadas/active/{name}/` and the entry in `.cicadas/registry.json`; with a remote, the pushed branch has the same tip.
  - `branch feat/x --initiative {name}` succeeds from the run's worktree and from the person's checkout. The resulting registry holds both the initiative and the feature.
  - If the person's `registry.json` is modified, untracked or ignored, `branch` stops before the checkout, changes nothing and names the workspace to use.

### FR-4: Existing modes and gates keep working

- **Requirement:** Interactive mode is unchanged, `commit=false` is unchanged except for the wider overlap check, and a run started before this change can be finished (source 4 and 5).
- **Acceptance criteria:**
  - A `commit=false` run creates no commit, branch or worktree before kickoff, and kicks off as it does today.
  - Existing interactive kickoff and branch tests pass without edits.
  - A commit-enabled run whose `run.json` is only in the starting checkout reaches `kicked_off`, and its new commits are on `initiative/{name}`. If the copy is interrupted, the next command redoes it from the untouched original.
  - Module overlap with a feature registered in any worktree of the repository escalates, unless that work is already merged. An unreadable registry escalates too.

### FR-5: Owner records

- **Requirement:** Every worktree Cicadas creates records its initiative, branch and creation time where all checkouts can read it, uncommitted and without a server (source 6). The default location and `--worktree-dir` are unchanged (source 9).
- **Acceptance criteria:**
  - Worktrees made by `kickoff --worktree`, by `branch` (with and without `--worktree-dir`) and by a headless run show the right owner from a second checkout.
  - Two worktrees created at the same time both keep their records.
  - Removing a worktree removes its record, and `git status` never shows one.

### FR-6: Worktree status

- **Requirement:** `status` lists linked worktrees with owner, branch, merged or not, dirty or clean, and age. Others are shown as unowned and never touched automatically (source 7).
- **Acceptance criteria:**
  - From a checkout with an empty registry, `status` shows the correct values for a merged, an unmerged, a dirty and an unowned worktree.
  - A branch merged through the remote and fetched shows as merged while the local default branch is still behind. A new worktree without commits never shows as merged or removable.
  - The default branch itself is never flagged or cleaned up, whatever the merge ref is.
  - No command removes an unowned worktree unless its branch is named.

### FR-7: Stale worktrees

- **Requirement:** `cleanup-worktree` without arguments also flags worktrees whose initiative is merged or archived, or which had no commits for a configurable number of days, default 14 (source 8).
- **Acceptance criteria:**
  - Merged, archived and inactive worktrees are each flagged with the reason and whether removal would be allowed.
  - A worktree created today from an old commit is not inactive. Changing the configured days changes the result.
  - Removal still requires merged, pushed, clean and `--yes`, and is never forced. The dry run notes ignored files such as `.env` that would be deleted too.
  - `archive` run in another checkout lists the initiative's remaining worktrees and the cleanup command.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| An agent or person writes to the original draft folder, not the workspace | Medium | Medium | Commands return absolute paths and `workspace`; the runbook says to use them | Copy the file into the workspace |
| A full extra checkout is slow or large in a very big repository | Medium | Low | `commit=false` needs no worktree | Use `commit=false` |
| A project setting is not on the default branch | Medium | High | The policy is read from the calling checkout | Use `commit=false` |
| The change misbehaves | Low | Medium | Specs stay on `initiative/{name}` | Revert; finish the run from inside its worktree, which the old code supports |

## Observability and Testing Expectations

- **Observability:** Headless JSON gains `workspace`; `status` and `cleanup-worktree` show owner and reasons. No new logs or metrics.
- **Tests:** Real temporary repositories and linked worktrees, no git mocks. The git 2.5 listing path is tested with a wrapper `git` that rejects `worktree list`.
- **Manual verification:** None required.

## Open Questions

- None. Assumptions are in `decisions.md`.
