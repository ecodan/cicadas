---
summary: "Three feature branches. Owner records and the shared kickoff and branch changes come first. Reporting (status, cleanup-worktree, archive) and the headless workspace then build on them and share no files with each other. One final PR."
phase: "approach"
when_to_load:
  - "When starting a feature branch or reviewing partition scope, sequencing and dependencies."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts/worktrees.py"
  - "src/cicadas/scripts/cleanup_worktree.py"
  - "src/cicadas/scripts/headless_workspace.py"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Strategy"
---

# Approach: run-isolation

## Strategy

Build the shared part first, then two independent parts on top. Each branch leaves the full test suite passing. Feature branches merge into `initiative/run-isolation`, and one final PR goes to `master`.

## Partitions (Feature Branches)

### Partition 1: Owner records → `feat/worktree-owners`
**Modules**: `src/cicadas/scripts/worktrees.py`, `src/cicadas/scripts/utils.py`, `src/cicadas/scripts/kickoff.py`, `src/cicadas/scripts/branch.py`
**Scope**: Owner records, worktree listing that works on git 2.5, `default_ref`, `has_landed`, `kickoff(branch_ready=...)`, and the registry handling in `branch`. Covers FR-5 and part of FR-3.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py branch --help`

#### Acceptance Criteria
- [ ] Worktrees created by `kickoff --worktree`, `branch` and `branch --worktree-dir` have an owner that `read_owner` returns from a second checkout.
- [ ] After `git worktree move` the owner is still readable; after `git worktree remove` the file is gone.
- [ ] With a `git` wrapper that rejects `worktree list`, `list_worktrees` returns the same paths and branches.
- [ ] A feature started from an unrelated checkout leaves both the initiative and the feature in `registry.json`; with a modified, untracked or ignored `registry.json` it stops and changes nothing.
- [ ] `default_ref` is right for a local default branch that is equal, ahead, behind, diverged or missing.
- [ ] `has_landed` is false for a new branch behind the target and true for a fast-forward and a merge-commit merge.
- [ ] Existing tests in `tests/test_kickoff.py` and `tests/test_branch.py` pass unedited.

### Partition 2: Worktree reporting → `feat/worktree-report`
**Modules**: `src/cicadas/scripts/cleanup_worktree.py`, `src/cicadas/scripts/status.py`, `src/cicadas/scripts/archive.py`, `src/cicadas/SKILL.md`
**Scope**: One report used by `status` and `cleanup-worktree`, stale reasons, owner-aware merge targets, and leftovers after `archive`. Covers FR-6 and FR-7.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py status`

#### Acceptance Criteria
- [ ] From a second checkout with an empty registry, `status` shows correct values for a merged, an unmerged, a dirty and an unowned worktree.
- [ ] `cleanup-worktree` flags merged, archived and inactive worktrees with `removable` or `blocked: ...`.
- [ ] A branch merged on a bare remote and fetched is `[merged]` and removable while the local default branch is behind.
- [ ] With local `master` behind origin, `cleanup-worktree master --yes` is refused and a worktree on `master` is not flagged.
- [ ] The dry run names an ignored `.env`, and removal still works.
- [ ] `cleanup-worktree --yes` without names removes no worktree directory.
- [ ] `worktree_stale_days` of 1 and 30 give different results for a worktree inactive for 10 days.
- [ ] `archive --type initiative` in another checkout prints the remaining worktrees and the cleanup command.

### Partition 3: Headless workspace → `feat/headless-workspace`
**Modules**: `src/cicadas/scripts/headless_workspace.py`, `src/cicadas/scripts/headless.py`, `src/cicadas/scripts/headless_common.py`, `src/cicadas/scripts/headless_config.py`, `src/cicadas/scripts/headless_driver.py`, `src/cicadas/scripts/headless_review.py`, `src/cicadas/scripts/review_policy.py`, `src/cicadas/headless/HEADLESS.md`, `evals/headless/tools/run_decide.py`, `evals/headless/tools/run_scenario.py`
**Scope**: Create and enter the workspace, kick off inside it, adopt older runs. Covers FR-1, FR-2, FR-4 and the rest of FR-3.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- start: `python3 src/cicadas/scripts/cicadas.py headless --help`

#### Acceptance Criteria
- [ ] `start` to kickoff from a dirty, unrelated branch leaves `HEAD`, index, status and file contents identical, and `initiative/{name}` holds the specs and registry entry.
- [ ] With a bare remote, `origin/initiative/{name}` equals the local tip after kickoff.
- [ ] A run whose `run.json` exists only in the calling checkout reaches `kicked_off` with no new commits on the checked-out branch, also after an interrupted copy.
- [ ] A second run decided in the starting checkout escalates on modules registered in the first run's workspace, but not once that work is merged. A missing or unreadable worktree escalates with exit 10.
- [ ] A `commit=false` run creates no worktree, branch or commit before kickoff.
- [ ] `headless decide --json`, run as a subprocess by relative script path, prints exactly one JSON object.
- [ ] An uncommitted `escalate_all` policy in the calling checkout still escalates.

## Sequencing

Partition 1 goes first because the others import `worktrees.py` and use `default_ref`, `has_landed`, `create_worktree(..., initiative)` and `branch_ready`. Partitions 2 and 3 share no files and can go in either order or side by side.

### Partitions DAG

```yaml partitions
- name: feat/worktree-owners
  modules: [src/cicadas/scripts/worktrees.py, src/cicadas/scripts/utils.py, src/cicadas/scripts/kickoff.py, src/cicadas/scripts/branch.py]
  depends_on: []

- name: feat/worktree-report
  modules: [src/cicadas/scripts/cleanup_worktree.py, src/cicadas/scripts/status.py, src/cicadas/scripts/archive.py, src/cicadas/SKILL.md]
  depends_on: [feat/worktree-owners]

- name: feat/headless-workspace
  modules: [src/cicadas/scripts/headless_workspace.py, src/cicadas/scripts/headless.py, src/cicadas/scripts/headless_common.py, src/cicadas/scripts/headless_config.py, src/cicadas/scripts/headless_driver.py, src/cicadas/scripts/headless_review.py, src/cicadas/scripts/review_policy.py, src/cicadas/headless/HEADLESS.md, evals/headless/tools/run_decide.py, evals/headless/tools/run_scenario.py]
  depends_on: [feat/worktree-owners]
```

## Migrations & Compat

- Unfinished commit-enabled runs are copied into a workspace at their next writing command. The original folder and its commits are not changed.
- Worktrees made earlier have no owner record. They show an owner only in the checkout whose registry lists them.
- Rollback is a revert. A run already in a workspace can be finished by the old code from inside that worktree.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| A path still points at the calling checkout | The end-to-end test compares a full snapshot, and a subprocess test follows only returned paths |
| Existing tests rely on the old location | `test_commit_per_step_only_run_folder` is rewritten, and the eval tools used by one end-to-end test switch to `commit=false`. Other headless tests have no git repository |
| `status` output changes | Keep `[clean]`, `[dirty]` and `[MISSING]`, which existing tests check |

## Alternatives Considered

A private git index and a shared owner file were both rejected; see ADR-1 and ADR-5 in `tech-design.md`. Combining partitions 2 and 3 was rejected because they are unrelated to review.
