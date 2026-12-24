# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Canned judge for dry runs: reads the prompt on stdin and answers every label covered and every criterion passed."""

from __future__ import annotations

import json
import re
import sys

prompt: str = sys.stdin.read()
if "LABELS_START" in prompt:
    block: str = prompt.split("LABELS_START")[1].split("LABELS_END")[0]
    n: int = len(re.findall(r"^\d+\. ", block, re.MULTILINE))
    print(json.dumps({"covered": [True] * n, "requirements_total": 4, "requirements_unsupported": 0, "unsupported_examples": []}))
else:
    ids: list[str] = re.findall(r'"id": "([^"]+)"', prompt)
    print(json.dumps({"results": [{"id": i, "pass": True, "note": "canned"} for i in ids]}))
