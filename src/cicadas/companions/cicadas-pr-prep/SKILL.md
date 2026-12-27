---
name: cicadas-pr-prep
description: Check that a branch is ready before opening a pull request, and write its title and description from real evidence. Use when the user asks to prepare a PR, asks whether a branch is ready, or right before running open-pr, on Cicadas branches and on any other git branch. Finds foreign commits, merge conflicts and stale reviews, runs the project's own checks, and ends with READY, READY WITH NOTES or NOT READY. Does not open or merge the PR, and does not do the code review or QA.
---

# Cicadas PR Prep

Run this directly before `open-pr`, after canon and archive are committed when the branch has them. Evidence counts only for the commit it was collected on, so any later commit means collecting it again.

This skill is advice. It never opens, merges or blocks a PR. Do not use it to review code or to do QA; it only reads those results.

One script does what can be observed. You do what needs judgment. Below, `pr_prep.py` stands for `python3 {skill-dir}/scripts/pr_prep.py`, where `{skill-dir}` is the folder of this file.

Every command accepts `--json` and `--base REF`. Exit codes: 0 good, 1 bad, 2 could not evaluate. Run the commands one at a time. The evidence is in `.pr-prep/{branch}/`, which git ignores.

## Results you already have

On a Cicadas branch, test, coverage, QA and code review results saved with `cicadas record` are read automatically while the code is unchanged since they were saved. Do not run or judge them again; run `verdict` and see what is still missing.

## Steps

### 1. Check the branch

Fetch the base branch, then run `pr_prep.py check`. Fix each `[BLOCK]` line, or report it if it is not yours to fix. Read each `[WARN]` line and decide whether it matters.

If the base is wrong, pass `--base` once; it is remembered. It is used exactly as given, so `--base main` compares with the local `main`.

If the script lists foreign commits, see "Cleaning up history".

### 2. Run the project's gates

Find the checks in the repository, never from memory, in this order: CI configuration, project files (`Makefile`, `package.json`, `pyproject.toml` and similar), agent instructions (`AGENTS.md`, `CLAUDE.md`). Leave out steps that deploy, publish or need credentials.

```bash
pr_prep.py gate tests --source .github/workflows/ci.yml --run "make test"
pr_prep.py gate e2e --source package.json --not-run "needs a device"
```

- `--source` must be a file in the repository.
- When a gate fails, the script runs it again at the merge base in a temporary folder. Use `--setup "CMD"` if that folder needs dependencies first.
- `introduced`: the branch broke it. Fix it.
- `unknown`: the base run did not work. Fix the setup and run it again.
- `fails-at-base`: read both logs. Only if the same tests fail for the same reason, record `gate:NAME` as `n/a` with what you compared. If the base failed because something was missing there, fix `--setup`.
- An editable install can make the base run import this branch's code. Then the base result is wrong; set the import path in the command or reinstall in `--setup`.
- A timeout blocks. Raise `--timeout` for a slow gate. `--not-run` cannot replace a result that was observed.

### 3. Measure coverage

If the project can write an LCOV or Cobertura report, make one on the current commit and run `pr_prep.py coverage --report FILE`. Write the report into `.pr-prep/` so it does not count as an uncommitted file. Look at the uncovered lines and add tests where a failure would matter. No report is a note, not a blocker.

### 4. Judge the rest

`check` lists the ids that need a result. Look at the code and the specs for each one, then write a JSON file inside `.pr-prep/` and run `pr_prep.py record --from FILE`:

```json
{
  "title": "Add retry to the upload client",
  "risks": [{"where": "client.py:40", "why": "retries a non-idempotent call", "breaks": "a file is stored twice"}],
  "items": {
    "ac-1": {"status": "pass", "evidence": "test_upload.py::test_retry covers it"},
    "reflect": {"status": "pass", "evidence": "tech-design.md A1 records the new option"},
    "docs": {"status": "n/a", "evidence": "no user-visible change"},
    "qa": {"status": "not-run", "evidence": "no QA pass was done"}
  }
}
```

- `status` is `pass`, `fail`, `not-run` or `n/a`. Say where you looked. A guess is `not-run`.
- `ac-N`: one acceptance criterion each. Do not judge them as a group.
- `reflect`: a change to what was asked for, or to a design decision, is recorded as an amendment (`cicadas amend NAME --check` passes), and no spec misleads a partition that is not built yet. Specs do not have to match the finished code.
- `docs`: documentation and release notes match the change.
- `qa`: the result of a QA pass someone did. Do not invent one.
- `gates`: only `n/a`, only for a project that has no checks at all.

Name the two or three riskiest places. Look first at public contracts, then data and I/O, concurrency, error paths, security, and how much depends on the code.

### 5. Get the verdict

Run `pr_prep.py verdict`. It checks the branch again and prints the verdict, what to do about each blocker, and the `open-pr` command. `NOT READY` means stop: fix the blockers or report them. Never report a better verdict than the one printed.

### 6. Write the description

Write `.pr-prep/{branch}/description.md`. The repository's own template wins. Look in `.github/`, `.gitlab/`, `docs/`, the root, `CONTRIBUTING.md` and the agent instructions. Without one, write to the size `verdict` printed. Do not add sections a smaller size does not have.

| Size | When | Sections |
|---|---|---|
| small | up to 80 changed lines and 6 files | **What changes for users** (one or two sentences), **Checks** (the lines from `evidence.md`) |
| medium | up to 500 lines and 20 files | add **What was built** (by behavior) and **Riskiest places** (where, why, what breaks) |
| large | anything bigger | add **Out of scope** and **How to try it** (commands that work); offer the reviewer page |

A change to dependencies, CI, migrations, authentication or secrets is treated one size up. `verdict --size` overrides the choice.

The description says what is in the change and whether it is good. Do not put the comparison with the request in the description (`cicadas report NAME --changes`): the Builder settles those differences before the PR is opened.

Use plain sentences. No praise, no retelling of the diff. Say what is not done. Check that quoted text holds no secrets.

### 7. Hand over

For a larger change you can run `pr_prep.py page` to write one offline HTML page for reviewers. It declines when the change is trivial.

Then give the person the verdict, or run the printed command if opening the PR is your task. The command needs `cicadas` on the PATH; otherwise use `python {cicadas-dir}/scripts/cicadas.py open-pr` with the same options. Without Cicadas, use your code host's own tool with the same base, title and body file.

## Cleaning up history

The script only reports. Rewriting history can lose work, so:

1. Write a proposal: which commits to drop or squash and why, the exact commands, the name of a backup branch, and whether a force push follows.
2. Run it only after a person explicitly approves that proposal. Create the backup branch first.
3. After a squash or any other rewrite, run the code review again. A squash can put later code into the review's own commit, and then an old review looks current.
4. Start again at step 1 of the skill.

If no person is there to approve, leave the history alone and report the proposal with NOT READY.
