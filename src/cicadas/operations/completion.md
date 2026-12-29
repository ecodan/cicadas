---
summary: "Completing an initiative: the procedure, moved verbatim from SKILL.md."
read_when: "Read when completing an initiative: final check, canon, archive, report, merge and cleanup."
---

### Complete an Initiative
**When**: All feature branches merged into the initiative branch.

Canon synthesis and archive happen **on the initiative branch, before the PR**, so the one PR to `main` carries code + canon + archive and no follow-up commit is needed after the merge. The code on the initiative branch is final at this point, so canon synthesized from it matches what merges.

**Step 1 — Final check** (Agent Operation): compare the finished code with the original request, following `{cicadas-dir}/emergence/final-check.md`, and save the result. Hand it to a different model with a fresh context if your harness can; otherwise do it yourself and record that. Finish what is not met before going on.

**Step 2 — Reconcile canon on the initiative branch** (Agent Operation):
- Check out `initiative/{name}` (up to date with all merged features; rebase or merge `main` first if it has moved, and re-synthesize if canon files conflict — canon is replaced, not merged).
- Read: codebase on the initiative branch, active specs, existing canon, change ledger, and repo metadata
- If `repo_mode == normal-repo`: use the broad initiative-end synthesis flow
- If `repo_mode == large-repo` or `mega-repo`: use **targeted canon reconcile**
  - update touched slice packs by default
  - update neighboring slices only when interfaces, boundaries, or invariants changed
  - update `product-overview.md` / `tech-overview.md` only when durable repo-wide truth changed
  - create a new slice only if the initiative proved the current slice is too broad for future safe work
- **Extract Key Decisions** from active specs and embed in the affected canon files. The code wins: leave out a decision the code contradicts, and use the latest amendment instead of the text it replaces
- Produce `canon/summary.md` — 300–500 token agent-optimized snapshot (purpose, architecture, modules, conventions); used for context injection at branch start
- Present to Builder for review

Use the prompt in `{cicadas-dir}/templates/synthesis-prompt.md` to guide synthesis.

**Step 3 — Archive & commit** (on the initiative branch, after Builder approves canon):
```
python {cicadas-dir}/scripts/cicadas.py scan-repo        # regenerate repo metadata (large/mega repos)
python {cicadas-dir}/scripts/cicadas.py archive {initiative-name} --type initiative
python {cicadas-dir}/scripts/cicadas.py update-index --branch {initiative-name} --summary "..."
python {cicadas-dir}/scripts/cicadas.py report {initiative-name}        # build report, saved in the archive folder
git add .cicadas/ && git commit -m "chore(cicadas): synthesize canon and archive {initiative-name}"
git push origin initiative/{name}
```

`archive --type initiative` also removes each registered feature worktree via the same safety checks (merged, pushed, clean; never `--force` unless you pass it) and prints the `cleanup-worktree` command for the feature branches. Add `--delete-branches` to `git branch -d` the merged feature branches in the same step.

**Before the PR — settle the differences from the request**: run `python {cicadas-dir}/scripts/cicadas.py report {name} --changes` and tell the Builder, in plain words, how many requirements were met, how independent the check was, and each difference from the request. The Builder accepts each one or has it fixed; after a fix, run the final check again. Do not put it in the PR description: the PR says what is in the change and whether it is good. With no Builder present, do not wait: open the PR without it and list the differences in your hand-off reply; `report.html` keeps them.

**Step 4 — Merge to main**:
- If lifecycle has PR at initiatives: first see **Before Opening a PR** in `{cicadas-dir}/operations/feature.md`, then open a PR from `initiative/{name}` to main (`open-pr`), get review, merge the PR.
- Or merge directly: `git checkout main && git merge initiative/{name}`, push.
- The PR contains the code, the synthesized canon, and the archive. There is no post-merge commit.
- **Report instead of a long summary**: record the PR with `record pr`, then reply with the PR link, the path to `report.html` and anything under *What you need to do*, in a few lines. Link to the page; do not retell it. If `report` fails, say so and continue; it never blocks completion.
- After the PR merges, generate the page again to see the final state: `python {cicadas-dir}/scripts/cicadas.py report {name} --output {path-outside-the-repo}/report.html`. Nothing new to commit.

**Step 5 — Branch cleanup** (the only thing left after the merge): Offer to delete the initiative branch locally and on remote (if not already deleted by a PR merge). Locally, prefer `cleanup-worktree --initiative {name} --yes` (removes any leftover feature/initiative worktrees and runs `git branch -d`); the remote branch is never touched by Cicadas:
```
python {cicadas-dir}/scripts/cicadas.py cleanup-worktree --initiative {name}        # dry-run
python {cicadas-dir}/scripts/cicadas.py cleanup-worktree --initiative {name} --yes
git push origin --delete initiative/{name}
```

**Worktree hygiene**: each worktree is a full checkout (often hundreds of MB with venvs/node_modules), so remove it as soon as its branch is merged. Never `rm -rf` a worktree directory by hand; that leaves a dangling `.git/worktrees/*` entry (fix with `git worktree prune`, or `cleanup-worktree` with no arguments, which lists and prunes orphaned entries). Cleanup never uses `git branch -D` or `git worktree remove --force`. 

`status` and `cleanup-worktree` read the same report from any checkout:

- **Owner**: every worktree Cicadas creates records its initiative, branch and creation time inside the shared git directory. `owner: none` means Cicadas has no record of it.
- **State**: `[merged]`, `[not merged]`, `[no commits yet]` or `[merge unknown]`, plus `[clean]` or `[dirty]`. Merged work is checked against the default branch, or `origin/{default}` when it is ahead (run `git fetch` first).
- **Stale reasons**: `merged`, `missing`, and, only for owned worktrees, `initiative merged`, `archived` and `inactive Nd`. Inactive means no commit and no creation for more than `worktree_stale_days` days (`.cicadas/config.json`, default 14).
- Each stale line says `removable` or `blocked: ...`. `cleanup-worktree` without names removes no worktree directory; name the branch to remove one.

### Final Check
See `{cicadas-dir}/emergence/final-check.md`. Runs once per initiative, before canon.

**Record checks as they happen.** A ticked task is not proof: `cicadas report` shows a check as passed only from a saved result. Run each of these at the moment the work happens, and never record something that did not happen.

```
python {cicadas-dir}/scripts/cicadas.py record tests {name} [--junit F] [--coverage F] -- <test command>   # runs it and saves the result
python {cicadas-dir}/scripts/cicadas.py record qa {name} [--junit F] -- <functional test command>
python {cicadas-dir}/scripts/cicadas.py record review {name} --kind code|security|requirements \
    --verdict pass|notes|block --by self|separate --model <your model> [--findings file.md] [--met N --of M]
python {cicadas-dir}/scripts/cicadas.py record review {name} --kind requirements ... --changes check.json --builder-model <model>   # the final check
python {cicadas-dir}/scripts/cicadas.py record skip {name} --kind <kind> --reason "..."
python {cicadas-dir}/scripts/cicadas.py record pr {name} <url>          # after open-pr
```

`--by self` when you wrote the work being reviewed; `separate` only for a reviewer that started without the builder's conversation. Test commands and result files can be set once in `.cicadas/config.json` as `checks.tests` and `checks.qa`, each with `command`, `junit` and `coverage` (JUnit XML; Cobertura XML or LCOV).

**Task lines also count.** `cicadas report` reads them, so give each gate (tests, lint, code review, security review, requirement alignment, QA testing, Reflect, docs update, manual verification) its own task line, starting with the action. When a gate is deliberately not run, leave the task unchecked and end the line with a dash and `skipped: reason`, for example `- [ ] Security review — skipped: docs-only change`. Without a reason the gate stays open. Never check a task for work that was not done.
