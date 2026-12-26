---
summary: "Tasks for three partitions: owner records first, then worktree reporting and the headless workspace. Each task names its test. Canon, archive and one PR to master close the initiative."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts"
  - "tests"
index:
  owners: "## Partition: feat/worktree-owners"
  report: "## Partition: feat/worktree-report"
  workspace: "## Partition: feat/headless-workspace"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/worktree-owners"
---

# Tasks: run-isolation

## Partition: feat/worktree-owners

- [x] FR-5: Add `worktrees.py` with `write_owner` and `read_owner`. Done when tests cover reading from a second checkout, two simultaneous creations, `git worktree move`, removal, and an unreadable file. <!-- id: 1 -->
- [x] FR-5: Add `list_worktrees` with the fallback for git before 2.7. Done when a `git` wrapper that rejects `worktree list` gives the same paths and branches. <!-- id: 2 -->
- [x] FR-5: Make `create_worktree` record the owner, match existing paths exactly and capture git output; pass the initiative from `kickoff` and `branch`. Done when owners are right for `kickoff --worktree`, `branch` and `--worktree-dir`. <!-- id: 3 -->
- [x] FR-3: In `branch`, re-read the registry after a plain checkout. When only an owner record knows the initiative, print the workspace path and stop early if `registry.json` is modified, untracked or ignored. Done when a feature from an unrelated checkout keeps both entries, and each of the three cases leaves branch and files unchanged. <!-- id: 4 -->
- [x] FR-3, FR-4: Add `branch_ready` to `kickoff`. Done when it registers and promotes without creating or pushing a branch, and existing kickoff and branch tests pass unedited. <!-- id: 5 -->
- [x] FR-6, FR-7: Add `default_ref`. Done when `test_default_ref_equal_ahead_behind_diverged_missing` passes, including no origin and no default. <!-- id: 6 -->
- [x] FR-6: Add `has_landed`. Done when `test_new_branch_without_commits_has_not_landed` passes, along with fast-forward, merge-commit and expired-reflog cases, and a task branch or a pull that brought the work in. <!-- id: 7 -->

## Partition: feat/worktree-report

- [x] FR-6: Add `worktree_report` with owner, merged, dirty and age, using `list_worktrees` from `worktrees.py`; make merge targets and `--initiative` use owner records, with `default_ref` as the default target. Done when each state is tested from a checkout with an empty registry and `test_merged_on_origin_while_local_default_is_behind` and `test_new_worktree_is_never_merged_or_removable` pass. <!-- id: 20 -->
- [x] FR-7: Add the merged, initiative merged, archived and inactive reasons and `worktree_stale_days`. Done when tests cover each reason, a new worktree on an old commit, a reused initiative name, and an invalid setting. <!-- id: 21 -->
- [x] FR-7: Print reasons and blockers in `cleanup-worktree`, note ignored files in the dry run, and refuse to remove the current worktree or the default branch. Done when `--yes` without names removes no directory, and `test_default_branch_never_cleaned_when_local_is_behind_origin`, `test_dry_run_notes_ignored_env_without_blocking` and `test_cleanup_reports_branch_kept_when_git_refuses` pass. <!-- id: 22 -->
- [x] FR-6: Use `default_ref` in the lifecycle lines of `status`. Done when they agree with the worktree section after a fetch-only merge. <!-- id: 26 -->
- [x] FR-6: Use the report in `status` and remove `find_stale`. Done when merged, unmerged, dirty, unowned, detached and missing worktrees print as in `operator-experience.md`. <!-- id: 23 -->
- [x] FR-7: List leftover worktrees after `archive`. Done when `archive`, run in another checkout, prints the path and the cleanup command. <!-- id: 24 -->
- [x] FR-6, FR-7: Update the worktree parts of `SKILL.md`. Done when the setting, the owner display, the reasons and the ignored-files note are described. <!-- id: 25 -->

## Partition: feat/headless-workspace

- [ ] FR-1: Add `headless_workspace.py` with `find`, `create`, `entered` and `caller_root`. Done when tests cover every edge case in ADR-3, `branch_exists`, `wrong_branch`, and working in place on `initiative/{name}`. <!-- id: 40 -->
- [ ] FR-1: Enter the workspace in `headless.main` and create it in `cmd_start` after validation. Done when invalid presets create nothing, uncommitted requirements and reference files outside the draft folder resolve from any checkout, `start --restart` uses the workspace copy, and `test_commit_per_step_only_run_folder` is rewritten for the workspace. <!-- id: 41 -->
- [ ] FR-1, FR-2: Read the policy from the calling checkout, return usable paths plus `workspace`, and keep stored feedback paths repository-relative. Done when an uncommitted `escalate_all` policy escalates and a feedback round works from the calling checkout. <!-- id: 42 -->
- [ ] FR-3: In `kick`, call `kickoff` with `branch_ready`, commit, then push. Done when a bare remote has the same tip and `decide --json` in a subprocess prints one JSON object. <!-- id: 43 -->
- [ ] FR-4: Copy an older unfinished run into a workspace at its first writing command. Done when such runs in phases `drafting`, `needs_review` and `approved` reach `kicked_off` with no new commits on the checked-out branch, and `test_interrupted_adoption_is_redone_from_original` passes, including when the default branch already contains an old `drafts/{name}/run.json`. <!-- id: 44 -->
- [ ] FR-4: Add `active_registry` and use it in `decide`. Done when `test_second_run_escalates_on_modules_registered_in_first_workspace`, `test_merged_work_in_other_worktrees_does_not_escalate`, `test_unreadable_worktree_registry_escalates` and `test_missing_locked_worktree_escalates_and_printed_fix_clears_it` pass. <!-- id: 48 -->
- [ ] FR-4: Set `commit=false` in the two eval tools. Done when `test_synthetic_cases_decide_as_labelled` passes and a test shows that `commit=false` creates no worktree, branch or commit before kickoff. <!-- id: 45 -->
- [ ] FR-1, FR-2, FR-3: Add the end-to-end test: a dirty, unrelated branch, `start` to kickoff, identical snapshot, then a feature branch started from both places. Done when it passes. <!-- id: 46 -->
- [ ] FR-1, FR-4: Update `HEADLESS.md`: workspace, returned paths, where feedback goes, restart, which commands must run in the workspace, `--from initiative/{name}` for tweaks and bugs, and clean-up of an abandoned run. Done when `tests/test_headless_skill.py` passes. <!-- id: 47 -->

## Initiative Boundary

- [ ] Run the full test suite and update the user manual, README and release notes. <!-- id: 90 -->
- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: complete-initiative -->
- [ ] Open PR: initiative/run-isolation → master and await merge approval before continuing <!-- id: PR-initiative -->
