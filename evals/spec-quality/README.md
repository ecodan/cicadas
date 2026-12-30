# Spec-quality smoke check

Checks whether Cicadas drafts keep the facts of three fixed requests. The offline tier is free and runs in the normal tests. The live tier drafts and judges, and costs money.

    python3 -m unittest tests.test_spec_quality          # offline, free (also part of the full suite)
    python3 evals/spec-quality/run.py --dry-run          # plan and worst-case cost, no calls
    python3 evals/spec-quality/run.py --live --max-usd 10   # live run, paid, needs OPENROUTER_API_KEY

Exit codes: 0 pass, 1 fail (confirmed miss or structural), 3 invalid (a control was not run or not caught, or a fact could not be re-judged).
A live run writes `runs/<time>/report.md` and `calls.jsonl`: every paid call with its reason and raw reply, with the key redacted.
Measured cost: the first live run (three drafts, one control judge call) spent $0.56 of the $10 cap (technical brief, A3 and A4).

The offline tier protects the checks and rubrics, not drafting quality: it reads saved examples, so a worse template would not fail it. Only the live run tests drafting. Saved examples are created only after an approved live run.
