# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""run.json: the file-backed state machine for headless runs."""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

import spec_hash
from headless_config import policy_path, spec_folder
from utils import RULE_FILES, ensure_ignore_rules, get_project_root

SCHEMA_VERSION: int = 1
PHASES: tuple[str, ...] = (
    "configured", "drafting", "drafted", "needs_review", "revising", "blocked",
    "approved", "kicked_off", "failed", "abandoned",
)
TERMINAL: frozenset[str] = frozenset({"kicked_off", "failed", "abandoned"})

TRANSITIONS: dict[tuple[str, str], str] = {
    ("configured", "start"): "drafting",
    ("drafting", "plan_done"): "drafted",
    ("revising", "plan_done"): "drafted",
    ("drafting", "blocked"): "blocked",
    ("drafted", "blocked"): "blocked",
    ("revising", "blocked"): "blocked",
    ("drafting", "escalate"): "needs_review",
    ("drafted", "escalate"): "needs_review",
    ("revising", "escalate"): "needs_review",
    ("drafted", "auto_approve"): "approved",
    ("needs_review", "approve"): "approved",
    ("needs_review", "resume_feedback"): "revising",
    ("blocked", "resume_answers"): "drafting",
    ("blocked", "resume_feedback"): "revising",
    ("approved", "kicked_off"): "kicked_off",
    ("needs_review", "abandon"): "abandoned",
    ("blocked", "abandon"): "abandoned",
}


class RunStateError(Exception):
    """Unreadable, corrupt or illegal run state. Always maps to exit 1 (fail closed)."""

    def __init__(self, code: str, message: str, fix: str = "") -> None:
        super().__init__(message)
        self.code: str = code
        self.fix: str = fix


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_file(name: str) -> Path:
    return spec_folder(name) / "run.json"


@dataclass
class RunState:
    """Thin typed wrapper over the run.json dict; `data` is the source of truth."""

    name: str
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def phase(self) -> str:
        return str(self.data["phase"])

    @property
    def build_type(self) -> str:
        return str(self.data["build_type"])

    @property
    def profile(self) -> str | None:
        return self.data.get("initiative_profile")

    @property
    def plan(self) -> list[str]:
        return list(self.data.get("plan", []))

    @property
    def step_id(self) -> str:
        idx: int = int(self.data["step"]["index"])
        plan: list[str] = self.plan
        return plan[idx] if 0 <= idx < len(plan) else "drafting_complete"

    @property
    def folder(self) -> Path:
        return spec_folder(self.name)


def validate(data: Any) -> None:
    if not isinstance(data, dict):
        raise RunStateError("state_unreadable", "run.json is not an object", "restore run.json from git")
    if int(data.get("schema_version", 0)) != SCHEMA_VERSION:
        raise RunStateError("state_unreadable", f"unsupported run.json schema_version {data.get('schema_version')!r}", "upgrade cicadas")
    for key in ("name", "build_type", "phase", "step", "plan", "history"):
        if key not in data:
            raise RunStateError("state_unreadable", f"run.json missing key {key!r}", "restore run.json from git")
    if data["phase"] not in PHASES:
        raise RunStateError("state_unreadable", f"unknown phase {data['phase']!r}", "restore run.json from git")
    if not isinstance(data["step"], dict) or "index" not in data["step"]:
        raise RunStateError("state_unreadable", "run.json step is malformed", "restore run.json from git")


def load(name: str) -> RunState:
    path: Path = run_file(name)
    if not path.exists():
        raise RunStateError("no_run", f"no run.json for {name}", f"cicadas headless start {name}")
    try:
        data: Any = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise RunStateError("state_unreadable", f"cannot read {path}: {e}", "restore run.json from git") from e
    validate(data)
    return RunState(name, data)


def save(run: RunState) -> None:
    validate(run.data)
    path: Path = run.folder / "run.json"
    tmp: Path = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(run.data, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


def new_run_id() -> str:
    return f"{now()}-{uuid.uuid4().hex[:4]}"


def transition(run: RunState, event: str, **data: Any) -> RunState:
    """Apply an event to the run (mutates and returns it); raises on an illegal move."""
    if event == "fail":
        target: str = "failed"
    else:
        target = TRANSITIONS.get((run.phase, event), "")
        if not target:
            raise RunStateError("illegal_transition", f"cannot {event} from phase {run.phase}", f"run `headless verify {run.name}` to see the state")
    run.data["phase"] = target
    run.data["history"].append({"at": now(), "phase": target, "event": event, **{k: v for k, v in data.items() if isinstance(v, (str, int, float, bool))}})
    return run


@contextmanager
def locked(name: str) -> Iterator[None]:
    """Non-blocking exclusive flock on run.lock so two commands never interleave."""
    folder: Path = spec_folder(name)
    folder.mkdir(parents=True, exist_ok=True)
    fh = open(folder / "run.lock", "w")
    try:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise RunStateError("run_locked", f"another headless command is running for {name}", "wait and retry") from e
        yield
    finally:
        try:
            fcntl.flock(fh, fcntl.LOCK_UN)
        finally:
            fh.close()


def current_hash(run: RunState) -> str:
    return spec_hash.compute(run.folder, run.build_type, run.profile)


def git_preflight(run: RunState) -> None:
    """Refuse before any state is written if other changes are staged (they would be swept into the step commit)."""
    if run.data.get("commit") is False:
        return
    root: Path = get_project_root()
    if not (root / ".git").exists():
        return
    rel: str = str(run.folder.relative_to(root))
    staged: list[str] = subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=root).decode().split()
    if any(not p.startswith(rel + "/") and p not in RULE_FILES for p in staged):
        raise RunStateError("git_dirty", "other changes are staged; refusing to commit the run step", "commit or unstage them first")


# What the ignore rules cover in a run folder. `-f` overrides those rules, so they are left out by name.
LOCAL_ONLY: tuple[str, ...] = ("reviews", "review.md", "security-review.md", "report.html", "review-input", "spec-review.json", "escalation.md")


def git_commit_step(run: RunState, step: str, extra: list[str] | None = None) -> None:
    """Commit only the run folder (plus any extra paths, e.g. kickoff's registry change) on the current branch."""
    if run.data.get("commit") is False:
        return
    root: Path = get_project_root()
    if not (root / ".git").exists():
        return
    folder: Path = run.folder
    try:
        rel: str = str(folder.relative_to(root))
        paths: list[str] = [rel]
        ensure_ignore_rules(root)
        for extra_path in [*RULE_FILES, *(extra or [])]:
            if (root / extra_path).exists() or subprocess.run(["git", "ls-files", "--error-unmatch", extra_path], cwd=root, capture_output=True).returncode == 0:
                paths.append(extra_path)
        paths += [f":(exclude){rel}/{name}" for name in LOCAL_ONLY]
        subprocess.run(["git", "add", "-A", "-f", "--", *paths], cwd=root, check=True, capture_output=True)
        if subprocess.run(["git", "diff", "--cached", "--quiet", "--", *paths], cwd=root).returncode == 0:
            return
        subprocess.run(["git", "commit", "-q", "-m", f"headless({run.name}): {step}", "--", *paths], cwd=root, check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        raise RunStateError("git_failed", f"git persistence failed: {e.stderr.decode()[:200] if e.stderr else e}", "fix the repository state and rerun") from e


def decision_reasons(data: dict[str, Any]) -> list[dict[str, str]]:
    """Reasons recorded by `decide`, each with a `kind`; records written before kinds existed read as hard."""
    return [{"kind": "hard", **r} for r in (data.get("decision") or {}).get("reasons", [])]


def decision_warnings(data: dict[str, Any]) -> list[dict[str, str]]:
    """Soft-signal warnings recorded by `decide`; older run records have none."""
    return list((data.get("decision") or {}).get("warnings", []))


@dataclass(frozen=True)
class ApprovalCheck:
    ok: bool
    code: str = ""
    message: str = ""


def _policy_gate_all() -> bool:
    try:
        p: Path = policy_path()
        return bool(json.loads(p.read_text()).get("gate_all_kickoffs")) if p.exists() else False
    except (OSError, ValueError, AttributeError):
        return True  # unreadable policy: fail closed


def approval_required(name: str) -> bool:
    """True if kickoff of this initiative must carry a valid approval (cannot be bypassed by deleting run.json)."""
    folder: Path = spec_folder(name)
    if (folder / "run.json").exists() or os.environ.get("CICADAS_REQUIRE_APPROVAL") == "1" or _policy_gate_all():
        return True
    try:
        cfg: Any = json.loads((folder / "emergence-config.json").read_text())
        return bool(cfg.get("headless"))
    except (OSError, ValueError, AttributeError):
        return False


def approval_valid_after_kickoff(name: str) -> ApprovalCheck:
    """Like approval_valid but for a run already kicked off (phase kicked_off)."""
    try:
        run: RunState = load(name)
    except RunStateError as e:
        return ApprovalCheck(False, "state_unreadable", str(e))
    approval: Any = run.data.get("approval")
    if not isinstance(approval, dict) or approval.get("hash") != current_hash(run):
        return ApprovalCheck(False, "hash_mismatch", "specs differ from the approved spec-set hash")
    return ApprovalCheck(True)


def approval_valid(name: str) -> ApprovalCheck:
    """Validate that run.json holds an approval for exactly the current spec-set hash."""
    try:
        run: RunState = load(name)
    except RunStateError as e:
        code: str = "state_unreadable" if e.code != "no_run" else "approval_required"
        return ApprovalCheck(False, code, str(e))
    approval: Any = run.data.get("approval")
    if run.phase != "approved" or not isinstance(approval, dict) or approval.get("path") not in ("auto", "human"):
        return ApprovalCheck(False, "approval_required", f"run is in phase {run.phase}; no valid approval recorded")
    try:
        now_hash: str = current_hash(run)
    except (OSError, ValueError) as e:
        return ApprovalCheck(False, "state_unreadable", str(e))
    if approval.get("hash") != now_hash:
        return ApprovalCheck(False, "hash_mismatch", "specs changed since approval; approval covers a different spec-set hash")
    return ApprovalCheck(True)


def mark_kicked_off(name: str) -> None:
    """After kickoff moved the folder, record kicked_off on an approved headless run (no-op otherwise)."""
    path: Path = run_file(name)
    if not path.exists():
        return
    run: RunState = load(name)
    if run.phase == "approved":
        transition(run, "kicked_off")
        run.data["outcome"] = "approved"
        save(run)
