# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Judge adapter: one paid OpenRouter chat call per invocation (stdlib only).

Reads the prompt on stdin. Writes one JSON envelope on stdout, the same shape as
`claude -p --output-format json`: {"result": "<text>", "total_cost_usd": <float>, "finish_reason": "...",
"completion_tokens": <int or null>}. The last two are diagnostics for the call log. A reply that does not state its cost
is charged at the full --max-budget-usd.

The key is read only from OPENROUTER_API_KEY. It is never printed, logged, stored, or put
on a command line. The model id comes from CICADAS_SPEC_QUALITY_JUDGE_MODEL and must have an
entry in PRICES below; an unlisted model is refused rather than guessed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import urllib.error
import urllib.request
from typing import Any

ENDPOINT: str = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL: str = "thinkingmachines/inkling-2-small"  # passed 10 of 10 gates on 2026-12-30; GLM Flash passed 8 of 10
# Reasoning tokens count against max_tokens (OpenRouter's reasoning-tokens docs,
# https://openrouter.ai/docs/use-cases/reasoning-tokens). At 4000 the model spent its whole allowance reasoning and
# returned an empty reply, so the limit is 16000 (under half a cent at the listed price) and effort is "low".
MAX_OUTPUT_TOKENS: int = 16000
REASONING_EFFORT: str = "low"  # sent as {"reasoning": {"effort": "low"}}; each judge model lists "reasoning" on the public model list
# USD per token (prompt, completion), copied from the public OpenRouter model list on 2026-12-29
# (https://openrouter.ai/api/v1/models). Re-check before a live run; a missing entry is refused.
PRICES: dict[str, tuple[float, float]] = {
    "z-ai/glm-5.3-flash": (0.000000075, 0.00000025),
    "thinkingmachines/inkling-2-mini": (0.00000002475, 0.000000099),
    "thinkingmachines/inkling-2-small": (0.00000019, 0.0000015),
}
CHARS_PER_TOKEN: float = 3.0  # conservative estimate for the pre-call check


def fail(message: str, code: int) -> None:
    print(message, file=sys.stderr)
    sys.exit(code)


def envelope(text: str, cost: float, finish_reason: str = "", completion_tokens: int | None = None) -> None:
    """The envelope the caller reads. finish_reason and completion_tokens are diagnostics for the call log only."""
    print(json.dumps({"result": text, "total_cost_usd": round(cost, 8), "finish_reason": finish_reason, "completion_tokens": completion_tokens}))


def plan(prompt: str, budget: float, price: tuple[float, float]) -> int:
    """Largest output allowance that keeps the estimated cost under budget; exit 3 when none fits."""
    p_in, p_out = price
    est_in: float = math.ceil(len(prompt) / CHARS_PER_TOKEN) * p_in
    room: float = budget - est_in
    if room <= 0:
        fail(f"refused: estimated input cost {est_in:.4f} USD exceeds the per-call budget {budget:.2f} USD", 3)
    return int(min(MAX_OUTPUT_TOKENS, room // p_out))


def call(model: str, key: str, prompt: str, max_tokens: int) -> dict[str, Any]:
    body: bytes = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0,
            "reasoning": {"effort": REASONING_EFFORT},
        }
    ).encode()
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        parsed: dict[str, Any] = json.loads(resp.read().decode())
    return parsed


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max-budget-usd", type=float, required=True)
    args = ap.parse_args(argv)

    key: str = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if not key:
        fail("OPENROUTER_API_KEY is not set; the judge cannot run.", 2)
    if any(c.isspace() for c in key):
        fail("OPENROUTER_API_KEY contains whitespace; fix the value. (The value is not printed.)", 2)
    model: str = os.environ.get("CICADAS_SPEC_QUALITY_JUDGE_MODEL", DEFAULT_MODEL)
    if model not in PRICES:
        fail(f"no price for model {model!r} in PRICES; add it from the public model list first.", 2)

    prompt: str = sys.stdin.read()
    max_tokens: int = plan(prompt, args.max_budget_usd, PRICES[model])
    try:
        parsed: dict[str, Any] = call(model, key, prompt, max_tokens)
        choice: dict[str, Any] = parsed["choices"][0]
        text: str = str(choice["message"].get("content") or "")
        finish_reason: str = str(choice.get("finish_reason") or "")
        usage: dict[str, Any] = parsed.get("usage", {}) or {}
        tokens: int | None = usage.get("completion_tokens") if isinstance(usage.get("completion_tokens"), int) else None
        if isinstance(usage.get("cost"), (int, float)):
            cost: float = float(usage["cost"])
        elif isinstance(usage.get("prompt_tokens"), int) and isinstance(usage.get("completion_tokens"), int):
            p_in, p_out = PRICES[model]
            cost = float(usage["prompt_tokens"]) * p_in + float(usage["completion_tokens"]) * p_out
        else:
            # The call was paid, but the reply does not say what it cost: charge the full ceiling, as for any unknown cost.
            cost = args.max_budget_usd
    except urllib.error.HTTPError as e:
        # The status line only; headers (which carry the key) are never printed.
        fail(f"OpenRouter returned HTTP {e.code}", 1)
    except Exception as e:  # noqa: BLE001 - any failure is reported by type only; headers are never printed
        # A call that could not be read (including a reply with an unexpected shape) is charged at the full ceiling.
        print(f"OpenRouter call failed: {type(e).__name__}", file=sys.stderr)
        envelope("", args.max_budget_usd)
        sys.exit(1)
    envelope(text, cost, finish_reason, tokens)


if __name__ == "__main__":
    main()
