# Spec-quality smoke check

Checks whether Cicadas drafts keep the facts of three fixed requests. The offline tier is free and runs in the normal tests. The live tier drafts and judges, and costs money.

    python3 -m unittest tests.test_spec_quality          # offline, free (also part of the full suite)
    python3 evals/spec-quality/run.py --dry-run          # plan and worst-case cost, no calls
    python3 evals/spec-quality/run.py --live --max-usd 10   # live run, paid, needs OPENROUTER_API_KEY

The offline tier protects the checks and rubrics, not drafting quality: it reads saved examples, so a worse template would not fail it. Only the live run tests drafting. Saved examples are created only after an approved live run.
