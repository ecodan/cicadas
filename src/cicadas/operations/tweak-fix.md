---
summary: "The whole lightweight path for a bug fix or tweak, from start questions to cleanup."
read_when: "Read when a change is a bug fix or a tweak, or when it grows into an initiative."
---

### Lightweight Paths (Bug Fixes & Tweaks)

This file replaces `implementation.md` and the start flow for a fix or tweak; the guardrails in `SKILL.md` still apply. `{default}` is the project's default branch.

#### 1. Is it small enough?
A **fix** is an isolated defect. A **tweak** is a small enhancement. When unsure which, or whether it is an initiative, ask. [Builder gate: scope-gate]

It is an **initiative** if it needs an architecture change, a database migration or a new dependency, if a tweak reaches 100 lines, or if a fix touches more than 2 to 3 modules. Found later? Halt, tell the Builder, and upgrade (`{cicadas-dir}/operations/start.md`): draft `tech-design.md`, `approach.md` and `tasks.md`, and move to `initiative/` and `feat/` branches.

#### 2. Start
Run these in order, even when the Builder already gave the answers. Show the plan first: define, draft, your review, kickoff, branch, implement, review, canon check, archive, PR, merge, cleanup.

1. **Name**: confirm it: "1. {their name}, 2. Other". [Builder gate: start-name]
2. **Folder**: create `.cicadas/drafts/{name}/`.
3. **PR**: ask "open a PR when merging to {default}? (yes / no)", then `python {cicadas-dir}/scripts/cicadas.py create-lifecycle {name} --no-pr-features` (yes, the default), adding `--no-pr-initiatives` for no. [Builder gate: start-pr] Confirm before overwriting an existing `lifecycle.json`. [Builder gate: start-lifecycle-rebuild]
4. **Review model**: only if neither `.cicadas/config.json` nor `~/.cicadas/config.json` sets `review_model`, ask (offer `auto`) and run `cicadas.py init --review-model <value>`. [Builder gate: review-model]

#### 3. Draft
Follow `{cicadas-dir}/emergence/tweak.md` or `{cicadas-dir}/emergence/bug-fix.md` to write `tweaklet.md` or `buglet.md` in the draft folder. Then **stop for the Builder's approval**. No code before it. Once approved, show the steps that remain. [Builder gate: no-proceed-without-approval]

#### 4. Kick off and branch
```
python {cicadas-dir}/scripts/cicadas.py kickoff {name} --intent "..."
python {cicadas-dir}/scripts/cicadas.py branch {fix|tweak}/{name} --intent "..." --modules "mod1,mod2" --initiative {name}
```
The branch forks from `{default}` in the current workspace; `--worktree`, or lightweight worktrees in config, gives a linked one.

#### 5. Build
- Do only the tasks in the approved `tweaklet.md` or `buglet.md`, and write code only on the `fix/` or `tweak/` branch. If a task needs files outside the declared modules, **stop** and tell the Builder.
- Tick a task in `active/{name}/tweaklet.md` or `buglet.md` only when its work is done. Do not rewrite the rest to match the code; there are no amendments on this path. After ticking, run `cicadas.py emit-event --initiative {name} --type task.complete --data '{"task_id": "<id>", "summary": "..."}'`; if it fails, carry on.
- Record checks as they happen: `cicadas.py record tests|qa {name} -- <test command>`, or `record skip {name} --kind <kind> --reason "..."`. A check deliberately not run stays unticked, ending `— skipped: reason`.
- Commit your work, and push the branch.

#### 6. Review
Before the PR or merge, code review and security review must both pass. Follow `{cicadas-dir}/operations/review.md`.

#### 7. Finish (on the branch, before the PR)
1. Tell the Builder what turned out differently from the spec.
2. **Significance check**: if canon should change, synthesize it, show it to the Builder, and commit it once approved, before going on.
3. Archive:
```
python {cicadas-dir}/scripts/cicadas.py archive {name} --type initiative
python {cicadas-dir}/scripts/cicadas.py update-index --branch {fix|tweak}/{name} --summary "..."
python {cicadas-dir}/scripts/cicadas.py report {name}
git add .cicadas/ && git commit -m "chore(cicadas): archive {name}"
```

#### 8. PR, merge, cleanup
1. Use the `cicadas-pr-prep` skill (else read `{cicadas-dir}/companions/cicadas-pr-prep/SKILL.md`; if absent, carry on and tell the Builder). It is advice.
2. If a PR was chosen, with step 1 (Before Opening a PR) done, push the branch again (`open-pr` does not push), then run `python {cicadas-dir}/scripts/cicadas.py open-pr --base {default}`. The PR holds the code and the archive.
3. Reply in a few lines: PR link, path to `report.html`, open items. A failed `report` never blocks.
4. **Stop**: say "Waiting for merge approval before continuing." You never merge a PR; the Builder does. Tick an `Open PR` task after they confirm.
5. With **no PR** chosen, stop the same way and merge only after the Builder says so: `git checkout {default} && git merge {fix|tweak}/{name} && git push origin {default}`. If the branch is in a linked worktree, run this in the main checkout.
6. After the merge, run `cicadas.py report {name} --output {path-outside-the-repo}/report.html`, then offer to delete the branch. Switch to an up-to-date `{default}` first: `git branch -d {fix|tweak}/{name}` and `git push origin --delete {fix|tweak}/{name}`. For a linked worktree, replace the first command with `cicadas.py cleanup-worktree {fix|tweak}/{name} --target {default}` (a dry run), then again with `--yes`, from the main checkout.
