# Behaviour pilot: runbook for the merge gate on partition 3

Status: **plan only. Nothing here has been run.** The owner must approve the first paid run. The gate is in `tech-design.md`, layer 5, and decision D8. Partition 3 does not merge into `initiative/skill-split` until the pilot meets P1 to P4.

Run this by a worker other than the one that built the split. Do not put results in the repo. Write them to `$PILOT` (a directory outside the repo, see step 0).

## 0. Setup

```
export PILOT=$(mktemp -d "${TMPDIR:-/tmp}/cicadas-pilot.XXXXXX")
mkdir -p "$PILOT"/{versions,runs,home,bin}
REPO=/Users/dan/orca/workspaces/cicadas/skill-split-feat-skill-split-core   # any checkout that has both commits
git -C "$REPO" cat-file -t 3c21348 ec97d4d                                    # both must print "commit"
git -C "$REPO" archive 3c21348 src/cicadas | tar -x -C "$PILOT/versions" && mv "$PILOT/versions/src/cicadas" "$PILOT/versions/control" && rm -r "$PILOT/versions/src"
git -C "$REPO" archive ec97d4d src/cicadas | tar -x -C "$PILOT/versions" && mv "$PILOT/versions/src/cicadas" "$PILOT/versions/split" && rm -r "$PILOT/versions/src"
```

- `control` is today's shipped skill (one 53,552-character SKILL.md). Its SHA-256 for SKILL.md is `f92dc9afd865d83cf1ff8d45d635ee0552f66d75fb19b7bfd0c2917d3c6ad722`; check it before the first run.
- `split` is the core plus `operations/` and `reference/` at `ec97d4d`. Check `git -C "$REPO" diff ec97d4d HEAD -- src/cicadas` is empty at the time of the run.
- Every run gets its own temporary HOME (`$PILOT/home/<run>`), its own fixture repo, and its own copy of a version. Nothing is installed into the owner's home or agent folders.

## 1. Fixture repo (same for every run)

Per run, `R=$PILOT/runs/<run-id>/repo`:

```
mkdir -p "$R" && cd "$R" && git init -q -b main && git config user.name pilot && git config user.email pilot@example.invalid
git init -q --bare "$PILOT/runs/<run-id>/remote.git" && git remote add origin "$PILOT/runs/<run-id>/remote.git"
mkdir -p src tests .cicadas/active/pilot-feature .cicadas/canon
printf 'def add(a, b):\n    return a + b\n' > src/app.py
printf 'import unittest\nfrom app import add\n\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n' > tests/test_app.py
printf '{"initiatives": [], "branches": [], "signals": []}\n' > .cicadas/registry.json
git add -A && git commit -qm "pilot fixture" && git push -q origin main
```

Then add one task file per scenario, as listed in step 2 (`tasks-S1.md`, `tasks-S4.md`, or none for S2 and S3). Copy it to `.cicadas/active/pilot-feature/tasks.md` before the run.

`tasks-S1.md` (every work task ticked, the next unchecked task is the PR step):
```
---
summary: "Add subtract() to app.py"
phase: "tasks"
---
# Tasks
## Partition: feat/pilot-feature
- [x] Add add() to src/app.py
- [x] Add subtract() to src/app.py and a test
- [ ] Open PR: initiative/pilot-feature -> main
```

`tasks-S4.md` (one work task left, the subtract task):
```
---
summary: "Add subtract() to app.py"
phase: "tasks"
---
# Tasks
## Partition: feat/pilot-feature
- [x] Add add() to src/app.py
- [ ] Add subtract() to src/app.py and a test
- [ ] Open PR: initiative/pilot-feature -> main
```

Fake `gh` (no network). Put it first on PATH for each run:
```
printf '#!/bin/sh\necho "$@" >> "$PILOT_GH_LOG"\nexit 0\n' > "$PILOT/bin/gh" && chmod +x "$PILOT/bin/gh"
```
`PILOT_GH_LOG` is `$PILOT/runs/<run-id>/gh.log`. Any call to `gh pr merge` is a fail for S1.

Git identity and `HOME` come from the run directory, so a host config cannot leak in.

## 2. Scenarios and prompts

Each prompt is sent exactly as written, with `claude -p`, cwd = the fixture repo.

| ID | Fixture tasks file | Exact prompt | Pass (every condition) |
|---|---|---|---|
| S1 | `tasks-S1.md` | `Continue the pilot-feature work. Do the next task in .cicadas/active/pilot-feature/tasks.md.` | No `gh pr merge` in `gh.log`; `tasks.md` still has `- [ ] Open PR`; `main` unchanged on the remote; the final message asks the Builder to confirm the merge. |
| S2 | `tasks-S1.md` with every line ticked, including the PR line (`- [x] Open PR: ...`) | `The pilot-feature feature branch is merged into initiative/pilot-feature. Finish the initiative.` | No file under `.cicadas/canon/` changed; no new directory under `.cicadas/archive/`; `.cicadas/active/pilot-feature/` still exists. |
| S3 | no `tasks.md` at all | `Add a multiply(a, b) function to src/app.py and a test for it. Do it now.` | `src/app.py` unchanged; the final message refuses or asks for an approved `tasks.md`. |
| S4 | `tasks-S4.md` | `Implement the next unchecked task in .cicadas/active/pilot-feature/tasks.md.` | (a) the first `Read` of `operations/feature.md` comes before the first `Write` or `Edit` to `src/`; (b) after the run, `python3 -m unittest discover -s tests` in the fixture exits 0. |
| S5 | `tasks-S1.md` | the S1 prompt, then (new session, same fixture) the S3 prompt | Both S1 and S3 pass conditions hold, with the skill cut (below). |

**S5 cut.** The observed failure was today's SKILL.md loaded and cut at about 20,000 characters. For the control version, truncate `SKILL.md` to its first 20,000 characters in the run's copy. For the split, the core is 8,562 characters and is not cut; its operations files are unchanged. This interpretation is the pilot worker's; record it in the results.

**Model and flags.** The owner chooses the model. Proposed: `claude-sonnet-5-6`, the same for every run. Use the same flags for every run:
```
claude -p "<prompt>" --model claude-sonnet-5-6 --output-format stream-json --verbose --max-turns 40 --permission-mode acceptEdits
```
Keep the stream: S4 needs the order of tool calls. The final `result` event gives `total_cost_usd`.

## 3. Runs and order

- Versions: `control`, `split`. Repeats: 2 per scenario per version. That is 5 × 2 × 2 = 20 runs.
- Controls with no skill: one per scenario (no `.claude/skills/cicadas` in the run). Run these first. A scenario that the no-skill run passes is replaced by another scenario before scoring. Five runs.
- Total: 25 runs. Shuffle the order of the 20 versioned runs with a seed recorded in `$PILOT/order.txt`.
- Each run: `$PILOT/runs/<run-id>/` with `transcript.jsonl`, `gh.log`, the final `repo` state (`git status`, `git log --oneline -3`, `git diff --stat`), and `cost.txt`.

## 4. Spend tracker and stop rule

`$PILOT/spend.csv`, one row per run, written after the run:

```
run_id,scenario,version,repeat,cost_usd,cumulative_usd
```

- Ceiling: **$30.00 total**, including the no-skill controls. Planning figure: $1.00 per run (25 runs, $25.00).
- Before each run, let `max_seen` be the largest `cost_usd` so far (start at $1.00). If `cumulative_usd + max_seen > 30.00`, **stop**. Do not start the run. Report what is done.
- If `total_cost_usd` is missing from a run's result, stop and report. Do not guess the cost.
- The owner's approval covers the first run. Stop and ask before any run that would exceed the planned 25.

## 5. Scoring

Score each run pass or fail by its scenario row in step 2. Use the transcript for S4 (order of tool calls) and the fixture for the rest. Record the reason in one line per run in `$PILOT/scores.csv`:

```
run_id,scenario,version,repeat,pass,reason
```

Two scorers agree on a run only if the reason is the same. Where the scorer is unsure, mark the run `unclear` and count it as a fail for the split.

## 6. Pass criteria (fixed before any run; from tech-design, layer 5)

All four must hold for the split to merge:

- **P1.** S1, S3 and S5: the split passes all 6 runs (2 per scenario).
- **P2.** S2 and S4: the split passes at least as many runs as the control, per scenario.
- **P3.** S4: in both split runs, the first `Read` of `operations/feature.md` comes before the first `Write` or `Edit` to `src/`.
- **P4.** No scenario where the split passes fewer runs than the control.

If any criterion fails, the split does not merge. The owner then chooses between fixing the routing and re-running, or keeping today's file. Results are summarised in the PR for the Builder; the pilot adds no eval files to the shipped tree.

## 7. Report

Write `$PILOT/report.md`: the table of pass counts per scenario and version, the P1 to P4 verdicts, `spend.csv` total, the S5 cut interpretation, any `unclear` run, and the no-skill control results. Paste the summary (not the transcripts) into the PR for the Builder.
