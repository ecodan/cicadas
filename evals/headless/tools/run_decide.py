# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Gavel script-SUT for Eval 2: build a drafted run from a synthetic artifact set and run the real `decide` and `verify`."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EVAL_ROOT, NAME, commit_all, eval_policy, new_repo, run_cli  # noqa: E402

import run_state as rs  # noqa: E402


def build(case_dir: Path, meta: dict[str, Any]) -> Path:
    repo: Path = new_repo("hl-decide-")
    folder: Path = repo / ".cicadas" / "drafts" / NAME
    folder.mkdir(parents=True)
    for f in case_dir.iterdir():
        if f.suffix == ".md":
            shutil.copy(f, folder / f.name)
    (folder / "requirements.md").write_text("# Synthetic\n\nA synthetic requirements source with a goal, an acceptance signal and an affected module src/tasktracker/cli.py.\n")
    commit_all(repo)
    pairs: list[str] = ["headless=true", f"build_type={meta['build']}", "requirements=requirements.md", "commit=false"] + ([f"initiative_profile={meta['profile']}"] if meta["profile"] else [])
    for sub, args in (("configure", pairs), ("start", [])):
        code, res, err = run_cli(repo, sub, NAME, *args)
        if code != 0:
            raise RuntimeError(f"{sub} failed: {res} {err}")
    os.chdir(repo)
    run = rs.load(NAME)
    run.data["phase"] = "drafted"
    run.data["step"]["index"] = len(run.plan)
    flags: dict[str, Any] = meta["flags"]
    if flags.get("escalated_once"):
        run.data["escalated_once"] = True
    if flags.get("intake_met") is False:
        run.data["intake"] = {"met": False, "failed_criteria": ["requirements-intake.has-acceptance-signal"]}
    rs.save(run)
    reg: dict[str, Any] = json.loads((repo / ".cicadas" / "registry.json").read_text())
    for b in meta["registry"]:
        reg["branches"][b["name"]] = {"initiative": b["initiative"], "modules": b["modules"], "intent": "other"}
    (repo / ".cicadas" / "registry.json").write_text(json.dumps(reg))
    eval_policy(repo, meta["mode"], sampling_rate=meta["sampling_rate"], schema=meta.get("schema", 1))
    real_hash: str = rs.current_hash(run)
    if meta["verdict_mode"] != "missing":
        v: str = (case_dir / "verdict.json").read_text().replace("@HASH@", "sha256:stale" if meta["verdict_mode"] == "stale" else real_hash)
        (folder / "spec-review.json").write_text(v)
    if flags.get("source_changed"):
        (folder / "requirements.md").write_text("# Changed after start\n\nSomething else entirely.\n")
    return repo


def main() -> int:
    cwd0: Path = Path.cwd()
    req: dict[str, Any] = json.loads((cwd0 / "request.json").read_text())
    sid: str = req["scenario_id"]
    case_dir: Path = EVAL_ROOT / "synthetic" / sid
    meta: dict[str, Any] = json.loads((case_dir / "case.json").read_text())
    repo: Path = build(case_dir, meta)
    code, res, err = run_cli(repo, "decide", NAME)
    vcode, vres, _ = run_cli(repo, "verify", NAME)
    out: dict[str, Any] = {"scenario": sid, "decision": res.get("decision"), "reasons": [r["code"] for r in res.get("reasons", [])], "warnings": [w["code"] for w in res.get("warnings", [])], "decide_exit": code, "verify_exit": vcode,
                           "error": res.get("error"), "stderr": err[-300:]}
    out_dir: Path = EVAL_ROOT / "runs" / os.environ.get("CICADAS_EVAL_RUN_LABEL", "latest") / "eval2" / sid
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=2))
    (cwd0 / "response.json").write_text(json.dumps({"status": "ok", "result": {"output": json.dumps(out)}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
