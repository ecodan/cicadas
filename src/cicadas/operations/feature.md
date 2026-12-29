---
summary: "Feature branches and PRs: the procedure, moved verbatim from SKILL.md."
read_when: "Read when starting a feature branch, working a partition, reflecting, amending a spec, reviewing code, or opening a PR."
---

### Start a Feature Branch (Registered)
**When**: Starting a partition of work defined in `approach.md`.

**Steps**:
1. **Semantic Intent Check (Agent)**: Read `registry.json`. Analyze new intent against all active feature intents for logical conflicts.
2. Ensure the intended parent ref exists locally or on `origin`.
3. **Script**: `python {cicadas-dir}/scripts/cicadas.py branch {branch-name} --intent "description" --modules "mod1,mod2" --initiative {initiative-name}`
4. Review warnings from both the Agent (intent conflicts) and the Script (module overlaps).
5. Branch is automatically pushed to remote by the script (`git push -u origin {branch-name}`), making it visible to collaborators.
6. Apply **Branch Reset** (`{cicadas-dir}/operations/handoff.md`, Context Reset Rules) before implementation: if the host supports clear/compact/fresh-start behavior, use it; then reload `canon/summary.md`, relevant spec front matter, and only the indexed sections needed for this branch.

### Task Branches (Inner Loop)
Task branches are ephemeral and unregistered; they fork from the feature branch.
1. Create task branch from feature branch: `git checkout -b task/{feature}/{task-name}`
2. Implement code.
3. **Reflect**: Tick the task only when its work is done, and record each check as it happens (Final Check in `{cicadas-dir}/operations/completion.md`: never check a task for work that was not done). When a partition finishes or changes course, pass on only what unfinished partitions need (see **Reflect**).
4. When the next task in `tasks.md` is `- [ ] Open PR: ...`, stop as Guardrail 7 says, and prepare the PR (see **Before Opening a PR**).
5. Builder reviews and approves the PR.
6. Merge the PR, delete the task branch. The agent discovers completion on the next `python {cicadas-dir}/scripts/cicadas.py status` run (git-based merge detection).

### Before Opening a PR

Before each step that opens a PR, use the `cicadas-pr-prep` skill. It checks the branch, collects evidence, writes the title and description, and gives a verdict. If your harness does not list it, read `{cicadas-dir}/companions/cicadas-pr-prep/SKILL.md`. If that is absent too, continue without it and tell the Builder. This is advice: `open-pr` does not require it.

### Complete a Feature Branch
**When**: All task branches merged into the feature branch.

**Steps**:
1. **Update index**: `python {cicadas-dir}/scripts/cicadas.py update-index --branch {name} --summary "..."`
2. **Open PR** (if lifecycle has PR at features): First see **Before Opening a PR**. Push branch, then open a Pull Request to `initiative/{name}` (use host CLI e.g. `gh pr create` or open in GitHub/GitLab/Bitbucket UI). Merge the PR when approved.
3. **Or merge directly**: `git checkout initiative/{name} && git merge {branch-name}` and `git push origin initiative/{name}` if not using PRs at this boundary.

4. **Clean up the worktree**: `python {cicadas-dir}/scripts/cicadas.py cleanup-worktree {branch-name}` (dry-run), then re-run with `--yes`. It removes the feature's linked worktree and `git branch -d`s the local branch, but only if the branch is merged into `initiative/{name}`, has no unpushed commits, the worktree has no uncommitted changes (`context.md` and `.DS_Store` are ignored) and you are not running it from that worktree. Anything else is skipped with the reason. The dry run names ignored files (such as `.env`) that removal would delete too.

**Key**: No synthesis, no archiving at this step. Active specs stay active for the partitions still to be built. Run **Reflect** once now: would an unfinished partition build the wrong thing from the specs as written?

### Semantic Intent Check
**Trigger**: Before starting a feature branch.
**Action**: Read `registry.json`, analyze the new intent against all active feature intents for logical conflicts. Module overlap alone is insufficient — this is an LLM reasoning step.

### Reflect
**Trigger**: A partition finishes, or changes course partway. Not every commit.
**Question**: Would an unfinished partition build the wrong thing if it followed the specs as written?

- **No** (most of the time): tick the finished tasks and leave the specs alone.
- **Yes**: correct only the lines of `approach.md` and `tasks.md` that the remaining work relies on, with their front matter, and amend any other document that is now wrong. If a partition that is affected is already underway, Signal it too.
- **Nothing left to build**: no plan updates.

In every case, a departure from what was asked for, or from a decision in `tech-design.md` (a different technology, interface, data model or structure), gets an amendment. Renames, new helper files and similar details do not.

At a partition boundary, also apply the corresponding reset rule (`{cicadas-dir}/operations/handoff.md`, Context Reset Rules).

### Amend a Spec
Kickoff saves the approved documents in `original/`; commit them with the specs. From then on:

| Document | Rule |
|---|---|
| `requirements.md` | Frozen |
| `prd.md`, `ux.md`, `technical-brief.md`, `operator-experience.md`, `tech-design.md` | The wording stays. Record a change with `amend` |
| `approach.md`, `tasks.md` | Edit freely, only to guide unfinished work |

```
python {cicadas-dir}/scripts/cicadas.py amend {name} --doc prd.md --section "FR-4 Export" \
    --now "Export runs in the background and notifies the user." --why "The source API is rate-limited." --effect loosens \
    --by agent --model <your model> --approved-by separate --approver-model <its model>
python {cicadas-dir}/scripts/cicadas.py amend {name} --check      # did anyone reword a spec silently?
```

- `--text` or `--text-file` instead of `--section` changes whole lines, `--new --title T --effect adds` adds something, and `--replaces A1` changes a block again.
- Record it **before** you write the code it covers. An amendment never stops the run and needs no human.
- Approval: best is a different model with a fresh context (`separate`). If you cannot start one, approve it yourself and say so (`same`). Use `human` only when a person did approve it.
- Tweaks and bug fixes take no amendments.

### Code Review
**Trigger**: End of a feature, fix, or tweak branch — before opening a PR or merging.
**Action**: Follow `{cicadas-dir}/emergence/code-review.md`. Commit first, then hand code review and security review each to its own new agent, with `cicadas.py review code|security` when it can run; review yourself only when none can be started, and record that. A `block` stops `open-pr`. The Builder retains merge authority.
