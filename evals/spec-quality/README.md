# Spec-quality smoke check

Checks whether Cicadas drafts keep the facts of three fixed requests. The offline tier is free and runs in the normal tests. The live tier drafts and judges, and costs money.

    python3 -m unittest tests.test_spec_quality                   # offline, free (also part of the full suite)
    python3 evals/spec-quality/run.py --dry-run                   # plan and worst-case cost, no calls
    python3 evals/spec-quality/run.py --controls-only --dry-run   # the control gate's plan, no calls
    python3 evals/spec-quality/run.py --controls-only             # control gate alone, paid, default cap $0.25
    python3 evals/spec-quality/run.py --live                      # live run, paid, default cap $3, needs OPENROUTER_API_KEY
    python3 evals/spec-quality/run.py --judge-trial 10            # the control gate 10 times for one judge model, paid, default cap $0.50

## The judge

The default judge is `thinkingmachines/inkling-2-small` on OpenRouter. It passed the control gate 10 of 10 times on 2026-12-30.
`z-ai/glm-5.3-flash` passed 8 of 10 the same day and is not the default. Set another judge with `CICADAS_SPEC_QUALITY_JUDGE_MODEL`.
A new judge must pass `--judge-trial 10` (all 10 of 10 gates) before it is used for a live run.

## What a run does

The live run judges the control gate first: the good copy (`controls/01-product-reminders/good`, must come back clean),
then C1 (fact F5 removed from every file, must be caught as missing or blurred) and C2 (FR-1.1 criteria replaced by "works correctly",
must be caught as restated). Any gate failure stops the run as invalid before a draft is paid for.

Each spec set is judged three times, independently. The majority decides per fact and per requirement. A `specified` vote counts only with a verified quote.
No majority, or fewer than three usable replies after one retry each, counts as not confirmed. A confirmed miss (a majority of `missing` or `blurred`) fails the run.

`--judge-trial N` runs the whole control gate N times for one judge model and writes `runs/<time>-trial/report.md`: the pass count, every wrong vote
(each copy, fact or requirement, and requirements the reply left out), and whether the spend cap stopped it. A trial stopped by its cap does not pass.
A judge is usable only if all 10 of 10 gates pass.

Exit codes: 0 pass, 1 fail (confirmed miss, structural, forbidden line, incomplete draft, or cap stop), 3 invalid (the control gate
failed, a control was not run, had no majority or was not caught, or a fact was not confirmed by a majority of the votes).
A live run writes `runs/<time>/report.md` and `calls.jsonl`: every paid call with its reason and raw reply, with the key redacted.
A controls-only run writes `runs/<time>-controls/` the same way.
Worst case at the per-call ceilings (`--dry-run` prints it): $2.61 for a full run, $0.18 for `--controls-only`, counting one retry per judge call.
The cap refuses any call it cannot pay for, so spend never exceeds it.

## What a pass means, and what it does not

Limit: the test catches lost requirements, not invented ones. The "nothing invented beyond the request" check (S6) is dropped from this version, by the owner's decision of 2026-12-29.
Anchor limit: the 01 F5 anchor (`email` or `push`) only notices the topic being dropped altogether.
S4 limit: the acceptance-criteria and citing-task check applies to technical briefs only, not PRDs (owner, 2026-12-30).

A pass means the 17 facts of three small requests (01 product reminders, 04 technical SQLite, 09 mixed CSV import) survived the drafter, one draft each,
and the judge found each one stated with a quote that appears in the draft. The control gate also showed that the judge catches one planted missing fact and one vague criterion.

A pass does not prove that the specs for large or vague requests are good: the check covers three small requests, one draft each.
Three votes at temperature 0 are not independent: the same model can repeat the same misreading three times, so the majority corrects less than the count suggests.

## Cost

The measured full live run (run `20261230T025458Z`, judge inkling-2-small) spent $0.59: Claude $0.56 for the three drafters and OpenRouter $0.03 for the judge.
That is about $0.60 a run, almost all of it drafting. The worst case is $2.61.

## Keys

A live run and any judge run need `OPENROUTER_API_KEY` in the environment (the drafter uses the local Claude Code CLI). Without it the run stops before any call.
The key is never printed, logged, stored, or put on a command line.

The offline tier protects the checks and rubrics, not drafting quality: it reads saved examples, so a worse template would not fail it. Only the live run tests drafting. Saved examples are created only after an approved live run.
