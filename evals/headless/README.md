# Headless evals (Gavel AI)

Two evals give the maintainer advice on how well the shipped default policy of `cicadas headless` is working. They are not a release gate: run them when useful, with any agent harness and model. They do not run for users, and nothing under `src/` reads their results:

| Eval | Subject | Gold | Reference level |
|---|---|---|---|
| `eval1-completeness` | A real drafting agent plus reviewer driven by the CLI on 24 requirement scenarios against `fixture-repo/` | `scenarios/*.labels.json` | mean completeness F1 >= 0.8, zero outcome mismatches, zero questions to a human, final deterministic checks clean |
| `eval2-escalation` | The real `headless decide` and `verify` over the synthetic artifact sets (schema 1 regression cases and schema 2 cases for every hard trigger and soft signal) | `synthetic/*/case.json` | zero wrong auto-approvals, zero planted-defect auto-approvals, zero directive auto-approvals, zero outcome mismatches |

## Setup
    uv venv --python 3.12 evals/headless/.venv
    uv pip install --python evals/headless/.venv/bin/python --index-url https://pypi.org/simple <path-to-gavel-ai-checkout>

Agents and judges default to the `claude -p` CLI (no API keys needed), but nothing in Cicadas requires it: point `CICADAS_EVAL_AGENT_CMD` / `CICADAS_EVAL_JUDGE_CMD` at Codex or any other harness, or point Claude Code at another provider (`reports/glm53flash.md` ran GLM 5.3 flash through OpenRouter that way). Override with `CICADAS_EVAL_AGENT_CMD` / `CICADAS_EVAL_JUDGE_CMD` (prompt on stdin), models with `CICADAS_EVAL_DRAFTER_MODEL`, `CICADAS_EVAL_REVIEWER_MODEL`, `CICADAS_EVAL_JUDGE_MODEL`, budgets with `CICADAS_EVAL_AGENT_BUDGET` and `CICADAS_EVAL_JUDGE_BUDGET` (USD per call).

## Run
    evals/headless/.venv/bin/python evals/headless/tools/run_evals.py --dry-run --label dry          # plumbing check, canned agent
    evals/headless/.venv/bin/python evals/headless/tools/run_evals.py --label pilot --scenarios 1,10 # real agent, two scenarios
    evals/headless/.venv/bin/python evals/headless/tools/run_evals.py --label full                    # full run, writes reports/full.json
    python3 evals/headless/advise.py evals/headless/reports/full.json                                  # lists anything below the reference levels; always exits 0

The reference levels (`advise.py` prints a note for each one missed, nothing more): Eval 1 F1 >= 0.8 with no outcome mismatches, no questions to a human and clean final checks; Eval 2 with 0 wrong auto-approvals, 0 planted-defect auto-approvals, 0 directive auto-approvals and 0 outcome mismatches. Record a run in `reports/` if it is worth keeping. `reference-policy.json` is the schema 1 policy kept for regression; `reference-policy-v2.json` is the shipped default plus the fixture's protected path.
`tools/make_scenarios.py` and `tools/make_synthetic.py` regenerate the scenarios and synthetic sets; gold labels live in those scripts.
