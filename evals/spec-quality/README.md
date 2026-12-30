# Spec-quality smoke check

Checks whether Cicadas drafts keep the facts of three fixed requests. The offline tier is free and runs in the normal tests. The live tier drafts and judges, and costs money.

    python3 -m unittest tests.test_spec_quality          # offline, free (also part of the full suite)
    python3 evals/spec-quality/run.py --dry-run          # plan and worst-case cost, no calls
    python3 evals/spec-quality/run.py --controls-only --dry-run   # the control gate's plan, no calls
    python3 evals/spec-quality/run.py --controls-only    # control gate alone, paid, default cap $0.25
    python3 evals/spec-quality/run.py --live --max-usd 3   # live run, paid, needs OPENROUTER_API_KEY

The live run judges the control gate first: the good copy (`controls/01-product-reminders/good`, must come back clean),
then C1 (fact F5 removed from every file, must be caught as missing or blurred, and the re-judge must agree) and C2 (FR-1.1 criteria replaced by "works correctly",
must be caught as restated). Any gate failure stops the run as invalid before a draft is paid for.

Exit codes: 0 pass, 1 fail (confirmed miss, structural, forbidden line, incomplete draft, or cap stop), 3 invalid (the control gate
failed, a control was not run or not caught, or a fact could not be re-judged).
A live run writes `runs/<time>/report.md` and `calls.jsonl`: every paid call with its reason and raw reply, with the key redacted.
A controls-only run writes `runs/<time>-controls/` the same way.
Worst case at the per-call ceilings (`--dry-run` prints it): $2.85 for a full run, $0.20 for `--controls-only`, counting one retry per judge call.
The cap refuses any call it cannot pay for, so spend never exceeds it.
Measured cost: the first live run (three drafts, one control judge call) spent $0.56 (technical brief, A3 and A4), before the output limit was raised.

The offline tier protects the checks and rubrics, not drafting quality: it reads saved examples, so a worse template would not fail it. Only the live run tests drafting. Saved examples are created only after an approved live run.
