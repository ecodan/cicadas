# Requirements: spec-quality smoke check

Source: the owner's request, 2026-12-29, copied from the task brief.

> Add a lightweight smoke check / QA eval to make sure Cicadas produces solid specs.

Constraints from the owner:

- Lightweight is the main constraint. Cut any design choice that makes it heavy.
- The eval is checked into the repo and shows whether Cicadas still produces solid specs.
- Study `evals/headless/` first and extend or reuse it where that is enough.
- Lessons to design around: averaged judge scores hid dropped requirements (95 to 76 across 11 briefs); a judge not checked against human labels is weak evidence; the earlier eval cost about $160; seeded defects are the test of the judge.
- Required: "solid" as checkable properties, 3 to 5 fixed requests with hand-checkable must-survive facts, two tiers (free deterministic offline check; on-demand live run with a hard spend cap of $10 or less per run), a pass/fail rule fixed in advance with noise handling and seeded-defect cases, when to run and one command, a salvage list from the Long-Specs worktree, and what the eval will not tell.
- Out of scope: testing whether agents follow the interactive workflow; a new framework or dependency; CI; changes to templates or drafting instructions.
- Do not kick off, implement, or run a paid eval as part of drafting.
