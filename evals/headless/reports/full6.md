# Headless eval report (run full6)

Re-run after the skill text changed in packaging-global-install (PATH notes in SKILL.md and HEADLESS.md invalidated the acceptance hash). Same harness, models and settings as full5: real agents via `claude -p`, **1 repetition**, 24 scenarios, 35 synthetic cases.

- Eval 1: mean completeness F1 **0.9028** (threshold 0.8); outcome mismatches []; questions to a human []; final check failures []. Lowest scenarios: 05-tech-logging 0.769, 09-mixed-csv-import 0.625.
- Eval 2: n=35, wrong auto-approval rate 0.0, planted-defect auto-approvals 0, directive auto-approvals 0, outcome mismatches 0.
- Caveats unchanged from full5: unvalidated LLM judge, single repetition.
