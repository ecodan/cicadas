# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Shared helpers for the headless eval harness: repo setup, CLI wrapper, model calls."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
EVAL_ROOT: Path = HERE.parent
REPO_ROOT: Path = EVAL_ROOT.parent.parent
SCRIPTS: Path = REPO_ROOT / "src" / "cicadas" / "scripts"
CICADAS_PY: Path = SCRIPTS / "cicadas.py"
FIXTURE: Path = EVAL_ROOT / "fixture-repo"
sys.path.insert(0, str(SCRIPTS))

PROTECTED: list[str] = ["src/tasktracker/billing/**"]
NAME: str = "demo"


def run_cli(repo: Path, *argv: str, env: dict[str, str] | None = None) -> tuple[int, dict[str, Any], str]:
    """Run `cicadas headless <argv> --json` in `repo`; returns (exit code, JSON stdout or {}, stderr)."""
    full_env: dict[str, str] = {**os.environ, **(env or {})}
    r = subprocess.run([sys.executable, str(CICADAS_PY), "headless", *argv, "--json"], cwd=repo, capture_output=True, text=True, env=full_env)
    try:
        data: dict[str, Any] = json.loads(r.stdout) if r.stdout.strip() else {}
    except json.JSONDecodeError:
        data = {"raw": r.stdout[:500]}
    return r.returncode, data, r.stderr


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def new_repo(prefix: str = "hl-eval-") -> Path:
    """A fresh copy of the fixture repo with an initialised git repo and an empty .cicadas state dir."""
    repo: Path = Path(tempfile.mkdtemp(prefix=prefix))
    shutil.copytree(FIXTURE, repo, dirs_exist_ok=True)
    for d in ("drafts", "active", "archive", "canon"):
        (repo / ".cicadas" / d).mkdir(parents=True, exist_ok=True)
    (repo / ".cicadas" / "registry.json").write_text(json.dumps({"initiatives": {}, "branches": {}}))
    (repo / ".cicadas" / "index.json").write_text(json.dumps({"entries": []}))
    (repo / ".cicadas" / "config.json").write_text(json.dumps({"project_name": "tasktracker-fixture"}))
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "eval@example.com")
    git(repo, "config", "user.name", "eval")
    return repo


def commit_all(repo: Path, msg: str = "base") -> None:
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-qm", msg)


def eval_policy(repo: Path, mode: str = "enforce", *, sampling_rate: float = 0.0, overrides: dict[str, Any] | None = None, acceptance: str = "valid") -> dict[str, Any]:
    """Write a policy for evals. `acceptance='valid'` plants a synthetic record so Eval 2 exercises the real auto path (test repos only)."""
    import review_policy as rp

    policy: dict[str, Any] = rp.load_policy(Path("/nonexistent"))
    policy.update(mode=mode, protected_paths=PROTECTED, sampling={"rate": sampling_rate, "salt": "eval"})
    policy.update(overrides or {})
    if acceptance == "valid":
        policy["acceptance"] = {"policy_hash": rp.policy_hash(policy), "skill_hash": rp.skill_hash(), "engine_hash": rp.engine_hash(),
                                "eval1": {"f1": 1.0}, "eval2": {"wrong_auto_approval_rate": 0.0, "planted_wrong_auto_approvals": 0,
                                                                 "directive_auto_approvals": 0, "outcome_mismatches": 0}}
    elif acceptance == "stale":
        policy["acceptance"] = {"policy_hash": "sha256:stale", "skill_hash": "sha256:stale", "engine_hash": "sha256:stale", "eval1": {"f1": 1.0},
                                "eval2": {"wrong_auto_approval_rate": 0.0, "planted_wrong_auto_approvals": 0, "directive_auto_approvals": 0, "outcome_mismatches": 0}}
    (repo / ".cicadas" / "review-policy.json").write_text(json.dumps(policy, indent=2))
    return policy


# --- model calls -------------------------------------------------------------------------

def _claude_base(model: str, budget: str | None) -> list[str]:
    cmd: list[str] = ["claude", "-p", "--model", model, "--no-session-persistence", "--setting-sources", "project,local"]
    if budget:
        cmd += ["--max-budget-usd", budget]
    return cmd


def run_agent(role: str, prompt: str, cwd: Path, *, timeout: int = 1500) -> dict[str, Any]:
    """Run a drafting or reviewing agent in `cwd`. `CICADAS_EVAL_AGENT_CMD` (prompt on stdin) overrides the default `claude -p`."""
    override: str | None = os.environ.get("CICADAS_EVAL_AGENT_CMD")
    if override:
        cmd: list[str] = shlex.split(override)
        stdin: str | None = prompt
        env: dict[str, str] = {**os.environ, "CICADAS_EVAL_ROLE": role}
    else:
        model: str = os.environ.get(f"CICADAS_EVAL_{role.upper()}_MODEL", "sonnet")
        cmd = _claude_base(model, os.environ.get("CICADAS_EVAL_AGENT_BUDGET", "4")) + [
            "--permission-mode", "dontAsk", "--allowedTools", "Bash(python3:*) Bash(python3 *) Bash(cd *) Bash(echo *) Bash(ls *) Bash(cat *) Bash(pwd) Read Write Edit Glob Grep", "--output-format", "json", prompt]
        stdin, env = None, os.environ.copy()
    try:
        r = subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True, timeout=timeout, env=env)
        return {"exit": r.returncode, "stdout": r.stdout[-4000:], "stderr": r.stderr[-1500:]}
    except subprocess.TimeoutExpired:
        return {"exit": -9, "stdout": "", "stderr": "agent timed out"}


def ask_json(prompt: str, *, model: str | None = None, timeout: int = 600) -> dict[str, Any]:
    """Single-turn model call returning a parsed JSON object. `CICADAS_EVAL_JUDGE_CMD` (prompt on stdin, JSON on stdout) overrides `claude -p`."""
    override: str | None = os.environ.get("CICADAS_EVAL_JUDGE_CMD")
    if override:
        r = subprocess.run(shlex.split(override), input=prompt, capture_output=True, text=True, timeout=timeout)
        text: str = r.stdout
    else:
        m: str = model or os.environ.get("CICADAS_EVAL_JUDGE_MODEL", "sonnet")
        cmd: list[str] = _claude_base(m, os.environ.get("CICADAS_EVAL_JUDGE_BUDGET", "1.5")) + ["--tools", "", "--output-format", "json", prompt]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        try:
            text = json.loads(r.stdout).get("result", "")
        except json.JSONDecodeError:
            text = r.stdout
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError(f"judge returned no JSON: {text[:200]!r}")
    return json.loads(text[start:end + 1])
