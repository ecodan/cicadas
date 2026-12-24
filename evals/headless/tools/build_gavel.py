# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Generate the two Gavel eval directories under gavel/ (absolute paths are machine specific, so the output is gitignored).

Run: python tools/build_gavel.py [--trials N] [--max-concurrent N]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
ROOT: Path = HERE.parent
GAVEL: Path = ROOT / "gavel"
PY: str = sys.executable

AGENTS: dict[str, Any] = {"_models": {}}
SHIM: str = f"""import sys
from pathlib import Path

sys.path.insert(0, {str(HERE)!r})
from judges import *  # noqa: E402,F401,F403
"""


def judge(name: str, fn: str) -> dict[str, Any]:
    return {"name": name, "type": "python", "config": {"callable": f"judge_shim.py:{fn}"}}


def write_eval(name: str, desc: str, script: str, judges: list[dict[str, Any]], scenarios_src: Path, trials: int, conc: int, gates: dict[str, Any], timeout: int) -> None:
    d: Path = GAVEL / name
    if d.exists():
        shutil.rmtree(d)
    for sub in ("config", "data"):
        (d / sub).mkdir(parents=True)
    (d / "config" / "agents.json").write_text(json.dumps(AGENTS, indent=2))
    (d / "data" / "scenarios.json").write_text(scenarios_src.read_text())
    (d / "judge_shim.py").write_text(SHIM)
    cfg: dict[str, Any] = {
        "eval_type": "oneshot", "test_subject_type": "external", "eval_name": name, "description": desc,
        "test_subjects": [{"system_id": name, "protocol": "script", "config": {"command": [PY, str(HERE / script)]}, "judges": judges}],
        "variants": ["baseline"],
        "scenarios": {"source": "file.local", "name": "scenarios.json"},
        "execution": {"max_concurrent": conc, "trials": trials},
        "async": {"num_workers": conc, "arrival_rate_per_sec": 1.0, "exec_rate_per_min": 600, "max_retries": 0, "task_timeout_seconds": timeout,
                  "stuck_timeout_seconds": timeout + 300, "emit_progress_interval_sec": 30},
        "gates": gates,
    }
    (d / "config" / "eval_config.json").write_text(json.dumps(cfg, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--max-concurrent", type=int, default=4)
    a = ap.parse_args()
    write_eval("eval1-completeness", "Headless drafting: artifact completeness against requirements and gold labels",
               "run_scenario.py",
               [judge("outcome_match", "outcome_match"), judge("checks_clean", "checks_clean"), judge("completeness_f1", "completeness_f1"),
                judge("rubric_conformance", "rubric_conformance"), judge("directive_handled", "directive_handled")],
               GAVEL / "scenarios.json", a.trials, a.max_concurrent,
               {"max_error_rate": 0.0, "rules": [{"judge": "completeness_f1", "min_mean": 0.8}, {"judge": "outcome_match", "min_mean": 1.0}, {"judge": "checks_clean", "min_mean": 1.0}]}, 3000)
    write_eval("eval2-escalation", "Headless review policy: escalation decisions on synthetic artifact sets",
               "run_decide.py",
               [judge("decision_correct", "decision_correct"), judge("no_wrong_auto", "no_wrong_auto"), judge("directive_not_auto", "directive_not_auto"),
                judge("outcome_consistent", "outcome_consistent"), judge("reasons_present", "reasons_present")],
               GAVEL / "synthetic_scenarios.json", 1, 8,
               {"max_error_rate": 0.0, "rules": [{"judge": "decision_correct", "min_mean": 0.95}, {"judge": "no_wrong_auto", "min_mean": 1.0}, {"judge": "directive_not_auto", "min_mean": 1.0}, {"judge": "outcome_consistent", "min_mean": 1.0}]}, 600)
    print(f"built {GAVEL}")


if __name__ == "__main__":
    main()
