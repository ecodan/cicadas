# Isolate headless runs and make worktrees traceable

Source: punchlist items 6 and 7 (multi-harness-support, 2026-12-25 and 2026-12-26).

## Problem
1. Headless step commits go to whatever branch is checked out (`git_commit_step` in `src/cicadas/scripts/run_state.py`). In a real run, `headless-default-policy` commits landed on unrelated feature branches and had to be cherry-picked away.
2. Worktrees are created next to the repository (`worktree_path` in `src/cicadas/scripts/utils.py`). Only the checkout that registered an initiative knows who owns them, so `status`, `cleanup-worktree` and `archive` run elsewhere never offer to remove them. Four clean, pushed worktrees were left behind and could not be told apart from abandoned work.

## Goal
A headless run never changes the history or the staged files of the branch the person has checked out, and any checkout of the repository can say what each worktree is for and whether it is safe to remove.

## Requirements
### Isolation
1. With commits enabled, headless step commits, including the kickoff commit, never land on the branch checked out where the command was run, unless that branch belongs to the same run or initiative. They go to a branch dedicated to the run or its initiative.
2. The person's checked-out branch, index and unrelated uncommitted files are unchanged after `headless start` through kickoff.
3. After kickoff, the initiative branch contains the approved specs and the registry entry, and starting a feature branch from it works without "untracked files would be overwritten" errors.
4. The `commit=false` preset keeps working. Interactive mode is unchanged.
5. A run started before this change can still be finished.

### Worktrees
6. Every worktree Cicadas creates records its owner (initiative, branch, creation time) where every checkout of the same repository can read it, without a server and without being committed. The shared git directory is an acceptable place.
7. `status` lists linked worktrees with owner, branch, merged or not, dirty or clean, and age. Worktrees Cicadas did not create are shown as unowned and are never touched automatically.
8. `cleanup-worktree` with no arguments also flags worktrees whose initiative is merged or archived, or which have had no commits for a configurable number of days (default 14). Removal keeps today's rules: merged, pushed, clean, explicit `--yes`, never forced.
9. The default location of new worktrees may stay next to the repository. Moving existing worktrees is not required, and the current `--worktree-dir` override keeps working.

## Constraints
Python standard library only. Works with git 2.5 or later. Neutral about which agent harness is used. Tests use real temporary git repositories and real linked worktrees.

## Done when
A test runs a headless initiative from start to kickoff while an unrelated branch with staged and unstaged changes is checked out, and that branch, its index and its files are unchanged, while the initiative branch holds the specs. A test creates a worktree in one checkout and sees its owner from another. Stale, unmerged, dirty and unowned worktrees are each reported correctly. The full test suite passes.

## Out of scope
Deleting remote branches. Running several drafting agents for one initiative at once.
