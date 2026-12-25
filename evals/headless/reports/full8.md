# Headless eval report (run full8)

Release-gate run for `headless-default-policy` (shipped default: `enforce`, hard triggers, soft warnings). Real drafting and reviewer agents via `claude -p`, **1 repetition**, 24 Eval 1 scenarios (Eval 1 runs under the schema 2 default policy), 66 Eval 2 synthetic cases (34 schema 1 regression cases, 32 schema 2 cases). Machine-readable result: `full8.json`; check with `python3 evals/headless/release_bar.py evals/headless/reports/full8.json`.

- Eval 1: mean completeness F1 **0.8423** (bar 0.8); questions to a human: none; one outcome mismatch and one failed final check, both `19-auto-overdue-count`.
- Eval 2: n=66, wrong auto-approvals **0**, planted-defect auto-approvals **0**, directive auto-approvals **0**, outcome mismatches **0**. Every hard trigger and every warn-only and extreme soft signal case decides as labelled.

## Release bar: NOT MET (one Eval 1 scenario)

`19-auto-overdue-count` (a bug whose report names a `date.today()` problem) ends `blocked` instead of `drafted`: the drafter uses the existing `bug-repro` gate to ask which caller shows the wrong overdue count, because `cli.py` never calls `overdue_summary`. Evidence it is not caused by this change:

- It also ends `blocked` on the previous skill text and policy (two further runs on the pre-change checkout) and on this branch (two further runs). It was `drafted` in `full6`, so agent behavior on this scenario has drifted since then.
- The decision logic and the new policy are not involved: the run never reaches `decide`.

Open question for the maintainer: either the scenario's gold label should become `blocked` (the question the agent asks is reasonable for this fixture) or the scenario text should state the caller. That is a judgement about the eval, so it is left unchanged here.

Caveats: single repetition, unvalidated LLM judge, one scenario decides the mismatch.
