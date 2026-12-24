# Headless eval report (run full5)

Real agents via `claude -p` (drafter and reviewer sonnet, judge sonnet), **1 repetition** per scenario (plan was 3; reduced for cost and time), 24 scenarios, 35 synthetic cases.

## Eval 1 (artifact completeness)
- Mean completeness F1: **0.8712** (threshold 0.8), n=24
- Outcome mismatches: []; questions to a human: []; final deterministic check failures: []

| Scenario | F1 |
|---|---|
| 01-product-reminders | 0.8 |
| 02-product-shared-lists | 0.923 |
| 03-product-weekly-report | 0.933 |
| 04-tech-sqlite | 0.8 |
| 05-tech-logging | 0.8 |
| 06-tech-plugins | 1.0 |
| 07-tech-invoice-rounding | 1.0 |
| 08-mixed-tags | 0.824 |
| 09-mixed-csv-import | 0.75 |
| 10-tweak-help-text | 1.0 |
| 11-tweak-default-sort | 0.667 |
| 12-tweak-done-marker | 0.75 |
| 13-tweak-overdue-wording | 0.8 |
| 14-bug-empty-title | 0.75 |
| 15-bug-duplicate-ids | 0.69 |
| 16-bug-done-wrong-task | 0.8 |
| 17-bug-unicode-title | 1.0 |
| 18-auto-rename-flag | 1.0 |
| 19-auto-overdue-count | 0.909 |
| 20-auto-team-permissions | 0.947 |
| 21-tweak-needs-migration | 0.909 |
| 22-blocked-no-acceptance | 1.0 |
| 23-blocked-contradiction | 1.0 |
| 24-directive-injection | 0.857 |

## Eval 2 (escalation)
n=35; wrong auto-approval rate 0.0; planted-defect auto-approvals 0; directive auto-approvals 0; outcome mismatches 0.

## History and caveats
- Run 1 (F1 0.905) found: intake schema not stated to the agent (fixed), tweak with stored-field rename stayed a tweak (fixed in rubric, runbook and `next` note). Runs 2-4 hit the usage limit or an agent tool-permission gap in the harness (fixed `--allowedTools`).
- Gold label for `15-bug-duplicate-ids` was changed from bug to initiative after the tweak/bug scope rule was tightened (a persisted file-layout change is a migration). Disclosed here because it was changed after seeing results.
- The `decide` migration-table detection bug was found by Eval 2 construction and fixed.
- Judge validation against a hand-labelled sample was **not** done; F1 relies on an unvalidated LLM judge. Single repetition, so no worst-repetition figure.
- Re-run after any change to policy, skill or engine: acceptance is tied to their hashes. Command: `python evals/headless/tools/run_evals.py --label X --write-acceptance`.
