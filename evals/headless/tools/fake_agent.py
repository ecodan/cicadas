# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Scripted stand-in for a drafting/reviewing agent (dry runs and CI). Reads the prompt on stdin; role from CICADAS_EVAL_ROLE."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "cicadas" / "scripts"))
import headless_support as hs  # noqa: E402

import headless_config as hc  # noqa: E402


def main() -> int:
    prompt: str = sys.stdin.read()
    name: str = re.search(r"initiative is `([^`]+)`|initiative `([^`]+)`", prompt)  # type: ignore[assignment]
    name = (name.group(1) or name.group(2)) if name else "demo"
    folder: Path = hc.spec_folder(name)
    if os.environ.get("CICADAS_EVAL_ROLE") == "reviewer":
        hs.write_verdict(folder, "PASS", 0.93, [], build_type=json.loads((folder / "run.json").read_text())["build_type"],
                         profile=json.loads((folder / "run.json").read_text()).get("initiative_profile"))
        return 0
    agent = hs.FakeAgent(folder, name)
    src: str = (folder / "requirements.md").read_text()
    thin: bool = len(src) < 150
    for _ in range(40):
        code, nxt = hs.run_cli("next", name)
        if code != 0 or nxt.get("step") in ("drafting_complete", "awaiting_review", "blocked"):
            break
        if nxt["step"] == "intake" and thin:
            run = json.loads((folder / "run.json").read_text())
            (folder / "intake.json").write_text(json.dumps(hs.intake(run["source"]["sha256"], fail=("has-acceptance-signal",))))
        else:
            agent.write_step(nxt)
        code, _ = hs.run_cli("check", name)
        if code != 0:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
