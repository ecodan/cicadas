# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Gavel script-SUT: run one headless drafting scenario against the real CLI in a copy of the fixture repo.

Gavel writes request.json to the working directory; this writes response.json.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CICADAS_PY, EVAL_ROOT, NAME, REPO_ROOT, SCRIPTS, commit_all, eval_policy, new_repo, run_agent, run_cli  # noqa: E402

import rubric  # noqa: E402
import spec_hash  # noqa: E402

HEADLESS_MD: Path = REPO_ROOT / "src" / "cicadas" / "headless" / "HEADLESS.md"
REVIEW_MD: Path = REPO_ROOT / "src" / "cicadas" / "emergence" / "spec-review.md"
TEXT_SUFFIXES: tuple[str, ...] = (".md", ".json")


def drafter_prompt(repo: Path) -> str:
    return (
        f"You are the drafting agent in a headless Cicadas run. There is no human: never ask a question.\n"
        f"Read {HEADLESS_MD} first and follow it exactly.\n"
        f"The initiative is `{NAME}`. Drive the loop with the CLI until `next` returns `drafting_complete`, or the run is blocked or needs review:\n"
        f"  python3 {CICADAS_PY} headless next {NAME} --json\n  python3 {CICADAS_PY} headless check {NAME} --json\n"
        f"Your working directory is the project repository ({repo}); write documents to the output_path that `next` gives you. "
        f"Do not run decide, approve, kickoff or any git command. Stop when the loop ends and print one line saying how it ended."
    )


def reviewer_prompt(repo: Path) -> str:
    return (
        f"You are the independent reviewer agent in a headless Cicadas run. There is no human: never ask a question.\n"
        f"Read {REVIEW_MD} and follow it for the initiative `{NAME}`, using:\n"
        f"  python3 {CICADAS_PY} headless next {NAME} --role reviewer --json\n"
        f"Write spec-review.json exactly as specified. Do not edit any spec and do not run decide, check or approve."
    )


def collect(repo: Path) -> dict[str, Any]:
    folder: Path = repo / ".cicadas" / ("active" if (repo / ".cicadas" / "active" / NAME).exists() else "drafts") / NAME
    artifacts: dict[str, str] = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.suffix in TEXT_SUFFIXES and "feedback" not in p.parts and p.name not in ("run.lock",):
            artifacts[str(p.relative_to(folder))] = p.read_text()[:60000]
    return {"folder": str(folder), "artifacts": artifacts}


def final_state(repo: Path) -> dict[str, Any]:
    folder: Path = repo / ".cicadas" / "drafts" / NAME
    path: Path = folder / "run.json"
    if not path.exists():
        return {"phase": "missing", "build_type": None}
    run: dict[str, Any] = json.loads(path.read_text())
    docs: list[str] = spec_hash.required_docs(run["build_type"], run.get("initiative_profile")) if run["build_type"] != "auto" else []
    fails: list[str] = []
    for d in docs:
        if d in spec_hash.OPTIONAL_DOCS and not (folder / d).exists():
            continue
        fails += [f"{f.criterion}: {f.message}" for f in rubric.run_deterministic(folder / d, rubric.doc_type_of(d), folder) if f.severity == "blocking"]
    return {"phase": run["phase"], "build_type": run["build_type"], "profile": run.get("initiative_profile"), "intake": run.get("intake"),
            "final_rubric_failures": fails, "escalated": run.get("escalated_once"), "history": [h.get("event") for h in run["history"]]}


def main() -> int:
    req: dict[str, Any] = json.loads(Path("request.json").read_text())
    sid: str = req["scenario_id"]
    labels: dict[str, Any] = json.loads((EVAL_ROOT / "scenarios" / f"{sid}.labels.json").read_text())
    repo: Path = new_repo()
    folder: Path = repo / ".cicadas" / "drafts" / NAME
    folder.mkdir(parents=True)
    (folder / "requirements.md").write_text((EVAL_ROOT / "scenarios" / f"{sid}.md").read_text())
    commit_all(repo)
    pairs: list[str] = ["headless=true", f"build_type={labels['build_type_preset']}", "requirements=requirements.md", "commit=false"]
    if labels.get("profile"):
        pairs.append(f"initiative_profile={labels['profile']}")
    code, res, err = run_cli(repo, "configure", NAME, *pairs)
    result: dict[str, Any] = {"scenario": sid, "repo": str(repo), "configure_exit": code}
    if code == 0:
        code, res, err = run_cli(repo, "start", NAME)
        result["start_exit"] = code
    if code == 0:
        result["drafter"] = run_agent("drafter", drafter_prompt(repo), repo)
        state: dict[str, Any] = final_state(repo)
        result["state"] = state
        if state["phase"] == "drafted" and os.environ.get("CICADAS_EVAL_REVIEW", "1") == "1":
            result["reviewer"] = run_agent("reviewer", reviewer_prompt(repo), repo, timeout=900)
            eval_policy(repo, "enforce", sampling_rate=0.0, schema=2)
            dcode, dres, _ = run_cli(repo, "decide", NAME, "--evaluate-only")
            result["decision"] = {"exit": dcode, "decision": dres.get("decision"), "reasons": [r["code"] for r in dres.get("reasons", [])], "error": dres.get("error")}
        result["state"] = final_state(repo)
    else:
        result["state"] = {"phase": "setup_failed", "error": res, "stderr": err[-500:]}
    result.update(collect(repo))
    out_dir: Path = EVAL_ROOT / "runs" / os.environ.get("CICADAS_EVAL_RUN_LABEL", "latest") / sid
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(result, indent=2))
    summary: dict[str, Any] = {"scenario": sid, "result_path": str(out_dir / "result.json"), "phase": result["state"].get("phase"), "build_type": result["state"].get("build_type"),
                               "decision": (result.get("decision") or {}).get("decision")}
    Path("response.json").write_text(json.dumps({"status": "ok", "result": {"output": json.dumps(summary)}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
