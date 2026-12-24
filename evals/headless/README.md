# Headless evals (Gavel AI)

Two evals gate `enforce` mode of `cicadas headless`:

| Eval | Subject | Gold | Gate |
|---|---|---|---|
| `eval1-completeness` | A real drafting agent plus reviewer driven by the CLI on 24 requirement scenarios against `fixture-repo/` | `scenarios/*.labels.json` | mean completeness F1 >= 0.8, zero outcome mismatches, zero questions to a human, final deterministic checks clean |
| `eval2-escalation` | The real `headless decide` and `verify` over 35 synthetic artifact sets | `synthetic/*/case.json` | zero planted-defect auto-approvals, wrong-auto-approval rate <= 5%, zero directive auto-approvals, zero outcome mismatches |

## Setup
    uv venv --python 3.12 evals/headless/.venv
    uv pip install --python evals/headless/.venv/bin/python --index-url https://pypi.org/simple <path-to-gavel-ai-checkout>

Agents and judges run through the `claude -p` CLI (no API keys needed). Override with `CICADAS_EVAL_AGENT_CMD` / `CICADAS_EVAL_JUDGE_CMD` (prompt on stdin), models with `CICADAS_EVAL_DRAFTER_MODEL`, `CICADAS_EVAL_REVIEWER_MODEL`, `CICADAS_EVAL_JUDGE_MODEL`, budgets with `CICADAS_EVAL_AGENT_BUDGET` and `CICADAS_EVAL_JUDGE_BUDGET` (USD per call).

## Run
    evals/headless/.venv/bin/python evals/headless/tools/run_evals.py --dry-run --label dry          # plumbing check, canned agent
    evals/headless/.venv/bin/python evals/headless/tools/run_evals.py --label pilot --scenarios 1,10 # real agent, two scenarios
    evals/headless/.venv/bin/python evals/headless/tools/run_evals.py --label full --write-acceptance

`--write-acceptance` writes `reference-policy.json` with an `acceptance` block (policy, skill and engine hashes) only when a full real run passes every threshold.
`tools/make_scenarios.py` and `tools/make_synthetic.py` regenerate the scenarios and synthetic sets; gold labels live in those scripts.
