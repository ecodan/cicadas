# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Review policy, verdict validation, fact extraction and the pure `decide` function."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import rubric
from check import modules_overlap
from headless_common import SKILL_DIR, HeadlessError
from headless_config import policy_path
from spec_hash import normalize

MODES: tuple[str, ...] = ("escalate_all", "enforce")
VERDICTS: tuple[str, ...] = ("PASS", "PASS_WITH_NOTES", "BLOCK")
CATEGORIES: tuple[str, ...] = ("new_dependency", "migration", "protected_path", "directive", "completeness", "consistency", "other")
REASON_ORDER: tuple[str, ...] = (
    "intake_incomplete", "reviewer_block", "low_confidence", "unresolved_findings", "suspected_directive", "protected_path",
    "new_dependency", "migration", "too_many_assumptions", "too_large", "module_overlap", "source_changed", "previously_escalated",
    "missing_verdict", "stale_verdict", "acceptance_missing_or_stale", "sampled", "policy_escalate_all",
)
DEFAULT_POLICY: dict[str, Any] = {
    "schema_version": 1, "mode": "escalate_all", "gate_all_kickoffs": False,
    "thresholds": {"min_confidence": 0.8, "max_partitions": 5, "max_tasks": 40, "max_assumptions": 3},
    "protected_paths": [], "sampling": {"rate": 0.05, "salt": "change-me"}, "approvers": [],
    "acceptance_thresholds": {"eval1_f1": 0.8, "eval2_wrong_auto_approvals_max": 0.05, "eval2_planted_wrong_auto_approvals_max": 0,
                              "directive_auto_approvals_max": 0, "outcome_mismatches_max": 0},
    "acceptance": None,
}


@dataclass(frozen=True)
class Reason:
    code: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "detail": self.detail}


@dataclass(frozen=True)
class Decision:
    value: Literal["auto_approve", "escalate", "blocked"]
    reasons: list[Reason] = field(default_factory=list)


@dataclass(frozen=True)
class Verdict:
    spec_set_hash: str
    verdict: str
    confidence: float
    findings: list[dict[str, Any]]


@dataclass(frozen=True)
class Facts:
    partitions: int = 0
    modules: tuple[str, ...] = ()
    task_count: int = 0
    new_dependencies: tuple[str, ...] = ()
    migrations: tuple[str, ...] = ()
    assumptions: int = 0
    directives: int = 0
    unresolved: tuple[str, ...] = ()
    protected_hits: tuple[str, ...] = ()
    overlaps: tuple[str, ...] = ()
    source_changed: bool = False


# --- policy ----------------------------------------------------------------------------

def load_policy(path: Path | None = None) -> dict[str, Any]:
    """Defaults merged with the committed policy; a malformed file fails closed."""
    p: Path = path or policy_path()
    policy: dict[str, Any] = json.loads(json.dumps(DEFAULT_POLICY))
    if not p.exists():
        return policy
    try:
        raw: Any = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise HeadlessError("policy_unreadable", f"cannot read {p}: {e}", "fix the JSON in the policy file") from e
    if not isinstance(raw, dict) or raw.get("mode", "escalate_all") not in MODES:
        raise HeadlessError("policy_unreadable", f"{p.name}: mode must be one of {MODES}", "set mode to escalate_all or enforce")
    for k, v in raw.items():
        if isinstance(v, dict) and isinstance(policy.get(k), dict):
            policy[k].update(v)
        else:
            policy[k] = v
    return policy


def policy_hash(policy: dict[str, Any]) -> str:
    body: dict[str, Any] = {k: v for k, v in policy.items() if k not in ("mode", "acceptance")}
    return "sha256:" + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _tree_hash(files: list[Path], base: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(str(f.relative_to(base)).encode() + b"\0" + normalize(f.read_bytes()) + b"\0")
    return "sha256:" + h.hexdigest()


ENGINE_FILES: tuple[str, ...] = ("headless.py", "headless_common.py", "headless_config.py", "headless_driver.py", "headless_review.py", "run_state.py",
                                 "spec_hash.py", "review_policy.py", "rubric.py")


def skill_hash() -> str:
    files: list[Path] = [f for d in ("emergence", "rubrics", "headless", "templates") if (SKILL_DIR / d).exists() for f in (SKILL_DIR / d).rglob("*") if f.is_file()]
    if (SKILL_DIR / "SKILL.md").exists():
        files.append(SKILL_DIR / "SKILL.md")
    return _tree_hash(files, SKILL_DIR)


def engine_hash() -> str:
    scripts: Path = SKILL_DIR / "scripts"
    return _tree_hash([scripts / n for n in ENGINE_FILES if (scripts / n).exists()], scripts)


def acceptance_valid(policy: dict[str, Any]) -> tuple[bool, str]:
    """True only when the acceptance record matches current hashes and meets policy-owned thresholds."""
    acc: Any = policy.get("acceptance")
    if not isinstance(acc, dict):
        return False, "no acceptance record"
    for key, now in (("policy_hash", policy_hash(policy)), ("skill_hash", skill_hash()), ("engine_hash", engine_hash())):
        if acc.get(key) != now:
            return False, f"{key} differs from the accepted one"
    t: dict[str, Any] = policy["acceptance_thresholds"]
    e1: dict[str, Any] = acc.get("eval1") or {}
    e2: dict[str, Any] = acc.get("eval2") or {}
    checks: list[tuple[bool, str]] = [
        (float(e1.get("f1", 0)) >= t["eval1_f1"], "eval1 f1 below threshold"),
        (float(e2.get("wrong_auto_approval_rate", 1)) <= t["eval2_wrong_auto_approvals_max"], "eval2 wrong auto-approval rate too high"),
        (int(e2.get("planted_wrong_auto_approvals", 1)) <= t["eval2_planted_wrong_auto_approvals_max"], "eval2 planted defect auto-approved"),
        (int(e2.get("directive_auto_approvals", 1)) <= t["directive_auto_approvals_max"], "eval2 directive auto-approved"),
        (int(e2.get("outcome_mismatches", 1)) <= t["outcome_mismatches_max"], "eval2 outcome mismatch"),
    ]
    for ok, msg in checks:
        if not ok:
            return False, msg
    return True, ""


# --- verdict ---------------------------------------------------------------------------

def load_verdict(path: Path) -> Verdict | None:
    """None if absent; HeadlessError(malformed_verdict) if the file fails schema validation."""
    if not path.exists():
        return None

    def bad(msg: str) -> HeadlessError:
        return HeadlessError("malformed_verdict", f"spec-review.json: {msg}", "have the reviewer rewrite it per spec-review.md")

    try:
        d: Any = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise bad(f"not valid JSON ({e})") from e
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise bad("schema_version must be 1")
    if d.get("verdict") not in VERDICTS:
        raise bad(f"verdict must be one of {VERDICTS}")
    conf: Any = d.get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise bad("confidence must be a number between 0 and 1")
    if not isinstance(d.get("spec_set_hash"), str):
        raise bad("spec_set_hash is required")
    findings: Any = d.get("findings", [])
    if not isinstance(findings, list):
        raise bad("findings must be a list")
    for f in findings:
        if not isinstance(f, dict) or f.get("severity") not in ("blocking", "advisory") or f.get("category") not in CATEGORIES or not f.get("message"):
            raise bad("each finding needs severity (blocking|advisory), category and message")
    return Verdict(d["spec_set_hash"], d["verdict"], float(conf), findings)


# --- facts -----------------------------------------------------------------------------

_DEP_RE: re.Pattern[str] = re.compile(r"\*\*New dependencies introduced:\*\*\s*\n((?:[ \t]*[-*].*\n?)+)")


def _list_items(block: str) -> list[str]:
    items: list[str] = [re.sub(r"^[-*]\s*", "", ln.strip()) for ln in block.splitlines() if ln.strip()]
    return [i for i in items if not re.match(r"^(none|n/a|no new)\b", i, re.IGNORECASE)]


def _read(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def _migration_rows(text: str) -> list[str]:
    """Rows answering Yes under any table column headed 'Migration Required' (wherever the table sits in the document)."""
    out: list[str] = []
    col: int | None = None
    for line in strip_fences_safe(text).splitlines():
        if not line.strip().startswith("|"):
            col = None
            continue
        cells: list[str] = [c.strip() for c in line.strip().strip("|").split("|")]
        if any("migration required" in c.lower() for c in cells):
            col = next(i for i, c in enumerate(cells) if "migration required" in c.lower())
        elif col is not None and col < len(cells) and re.match(r"^yes\b", cells[col], re.IGNORECASE):
            out.append(cells[0])
    return out


def strip_fences_safe(text: str) -> str:
    return rubric.strip_fences(text)


def collect_facts(folder: Path, build_type: str, decisions: list[dict[str, str]], registry: dict[str, Any], policy: dict[str, Any], name: str,
                  source_changed: bool = False) -> Facts:
    approach_text: str = _read(folder / "approach.md")
    parts: list[dict[str, Any]] = rubric.parse_partitions(approach_text, folder / "approach.md") if approach_text else []
    modules: list[str] = sorted({m for p in parts for m in p["modules"]})
    single: str = _read(folder / "tweaklet.md") + _read(folder / "buglet.md")
    if single:
        modules = sorted({m for m in re.findall(r"`([^`\s]+)`", single) if "/" in m})
    tasks_text: str = _read(folder / "tasks.md") or single
    task_count: int = len(re.findall(r"^- \[[ x]\] ", tasks_text, re.MULTILINE))
    m = _DEP_RE.search(_read(folder / "tech-design.md"))
    deps: list[str] = (_list_items(m.group(1)) if m else []) + [d["text"] or "dependency" for d in decisions if d["kind"] == "dependency"]
    migs: list[str] = [d["text"] or "migration" for d in decisions if d["kind"] == "migration"]
    migs += _migration_rows(_read(folder / "tech-design.md"))
    unresolved: list[str] = _list_items(rubric.section(_read(folder / "consistency-findings.md"), "Unresolved") or "")
    hits: list[str] = sorted({mod for mod in modules for pat in policy["protected_paths"] if fnmatch.fnmatch(mod, pat)})
    overlaps: list[str] = []
    for bname, info in registry.get("branches", {}).items():
        if info.get("initiative") != name:
            overlaps += sorted(modules_overlap(modules, info.get("modules", [])))
    return Facts(len(parts), tuple(modules), task_count, tuple(deps), tuple(migs), sum(1 for d in decisions if d["kind"] == "assumption"),
                 sum(1 for d in decisions if d["kind"] == "directive"), tuple(unresolved), tuple(hits), tuple(sorted(set(overlaps))), source_changed)


# --- decide ----------------------------------------------------------------------------

def sampled(spec_hash_value: str, policy: dict[str, Any]) -> bool:
    s: dict[str, Any] = policy["sampling"]
    n: int = int(hashlib.sha256((spec_hash_value + str(s["salt"])).encode()).hexdigest()[:8], 16) % 10000
    return n < float(s["rate"]) * 10000


def decide(facts: Facts, verdict: Verdict | None, policy: dict[str, Any], run_data: dict[str, Any], spec_set_hash: str,
           acceptance: tuple[bool, str] | None = None) -> Decision:
    """Pure decision over parsed facts. Collects every reason, ordered by REASON_ORDER."""
    intake: Any = run_data.get("intake")
    if isinstance(intake, dict) and intake.get("met") is False:
        return Decision("blocked", [Reason("intake_incomplete", "intake rubric has failed blocking criteria")])
    r: dict[str, Reason] = {}
    th: dict[str, Any] = policy["thresholds"]
    flags: set[str] = set()
    if verdict is None:
        r["missing_verdict"] = Reason("missing_verdict", "no spec-review.json")
    elif verdict.spec_set_hash != spec_set_hash:
        r["stale_verdict"] = Reason("stale_verdict", "spec-review.json reviewed a different spec-set hash")
    else:
        flags = {f["category"] for f in verdict.findings}
        if verdict.verdict == "BLOCK" or any(f["severity"] == "blocking" for f in verdict.findings):
            r["reviewer_block"] = Reason("reviewer_block", "reviewer verdict is BLOCK or has blocking findings")
        if verdict.confidence < th["min_confidence"]:
            r["low_confidence"] = Reason("low_confidence", f"confidence {verdict.confidence} < {th['min_confidence']}")
    if facts.unresolved:
        r["unresolved_findings"] = Reason("unresolved_findings", f"{len(facts.unresolved)} unresolved consistency findings")
    if facts.directives or "directive" in flags:
        r["suspected_directive"] = Reason("suspected_directive", "source or feedback contains agent-directed text")
    if facts.protected_hits or "protected_path" in flags:
        r["protected_path"] = Reason("protected_path", "touches protected paths: " + ", ".join(facts.protected_hits) if facts.protected_hits else "reviewer flagged a protected path")
    if facts.new_dependencies or "new_dependency" in flags:
        r["new_dependency"] = Reason("new_dependency", "introduces a new dependency")
    if facts.migrations or "migration" in flags:
        r["migration"] = Reason("migration", "requires a migration")
    if facts.assumptions > th["max_assumptions"]:
        r["too_many_assumptions"] = Reason("too_many_assumptions", f"{facts.assumptions} assumptions > {th['max_assumptions']}")
    if facts.partitions > th["max_partitions"] or facts.task_count > th["max_tasks"]:
        r["too_large"] = Reason("too_large", f"{facts.partitions} partitions, {facts.task_count} tasks exceed limits")
    if facts.overlaps:
        r["module_overlap"] = Reason("module_overlap", "overlaps modules of other work: " + ", ".join(facts.overlaps))
    if facts.source_changed:
        r["source_changed"] = Reason("source_changed", "requirements source changed after start")
    if run_data.get("escalated_once"):
        r["previously_escalated"] = Reason("previously_escalated", "this run was escalated before")
    if policy["mode"] == "escalate_all":
        r["policy_escalate_all"] = Reason("policy_escalate_all", "policy mode is escalate_all")
    elif policy["mode"] == "enforce":
        ok, why = acceptance if acceptance is not None else acceptance_valid(policy)
        if not ok:
            r["acceptance_missing_or_stale"] = Reason("acceptance_missing_or_stale", why)
    if sampled(spec_set_hash, policy):
        r["sampled"] = Reason("sampled", "selected for random human review")
    if r:
        return Decision("escalate", [r[c] for c in REASON_ORDER if c in r])
    return Decision("auto_approve", [])
