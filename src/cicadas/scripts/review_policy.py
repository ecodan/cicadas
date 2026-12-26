# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Review policy, verdict validation, fact extraction and the pure `decide` function."""

from __future__ import annotations

import copy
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
from spec_hash import required_docs

MODES: tuple[str, ...] = ("escalate_all", "enforce")
VERDICTS: tuple[str, ...] = ("PASS", "PASS_WITH_NOTES", "BLOCK")
CATEGORIES: tuple[str, ...] = ("new_dependency", "migration", "protected_path", "directive", "completeness", "consistency", "other")
REASON_ORDER: tuple[str, ...] = (
    "intake_incomplete", "reviewer_block", "low_confidence", "unresolved_findings", "suspected_directive", "protected_path",
    "new_dependency", "migration", "too_many_assumptions", "too_large", "module_overlap", "source_changed", "previously_escalated",
    "missing_verdict", "stale_verdict", "unread_document", "build_dependency", "sampled", "policy_escalate_all",
)
LEGACY_SCHEMA: int = 1
CURRENT_SCHEMA: int = 2
SOFT_SIGNALS: tuple[str, ...] = ("confidence", "assumptions", "build_dependencies", "partitions", "tasks")
DEFAULT_POLICY_FILE: Path = SKILL_DIR / "headless" / "default-policy.json"
IGNORED_POLICY_KEYS: tuple[str, ...] = ("acceptance", "acceptance_thresholds")
DEFAULT_POLICY: dict[str, Any] = {
    "schema_version": 1, "mode": "escalate_all", "gate_all_kickoffs": False,
    "thresholds": {"min_confidence": 0.8, "max_partitions": 5, "max_tasks": 40, "max_assumptions": 3},
    "protected_paths": [], "sampling": {"rate": 0.05, "salt": "change-me"}, "approvers": [],
}


@dataclass(frozen=True)
class Reason:
    code: str
    detail: str
    kind: str = "hard"  # "hard" always escalates; "soft" is a warning

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "detail": self.detail, "kind": self.kind}


@dataclass(frozen=True)
class Decision:
    value: Literal["auto_approve", "escalate", "blocked"]
    reasons: list[Reason] = field(default_factory=list)
    warnings: list[Reason] = field(default_factory=list)


@dataclass(frozen=True)
class Verdict:
    spec_set_hash: str
    verdict: str
    confidence: float
    findings: list[dict[str, Any]]
    files_read: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Facts:
    partitions: int = 0
    modules: tuple[str, ...] = ()
    task_count: int = 0
    new_dependencies: tuple[str, ...] = ()  # every new dependency, whatever its class
    migrations: tuple[str, ...] = ()
    assumptions: int = 0
    directives: int = 0
    unresolved: tuple[str, ...] = ()
    protected_hits: tuple[str, ...] = ()
    overlaps: tuple[str, ...] = ()
    source_changed: bool = False
    runtime_dependencies: tuple[str, ...] = ()
    build_dependencies: tuple[str, ...] = ()
    build_type: str = "initiative"
    doc_profile: str | None = None  # which document profile (product|technical|mixed); distinct from the policy file's `profile`
    unreadable_worktrees: tuple[str, ...] = ()  # worktrees whose active work cannot be seen
    skipped_entries: tuple[str, ...] = ()  # registered work left out of the overlap check


# --- policy ----------------------------------------------------------------------------

def packaged_default() -> dict[str, Any]:
    """The shipped schema 2 default policy (a fresh copy)."""
    return json.loads(DEFAULT_POLICY_FILE.read_text())


def merge_policy(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            merge_policy(base[k], v)
        else:
            base[k] = v
    return base


def load_policy(path: Path | None = None) -> dict[str, Any]:
    """Effective policy. No file: the packaged schema 2 default. Schema 2 file: merged over that default.
    Schema 1 (or no schema_version) file: merged over the legacy defaults, as before. A malformed file fails closed."""
    p: Path = path or policy_path()
    if not p.exists():
        return packaged_default()
    try:
        raw: Any = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise HeadlessError("policy_unreadable", f"cannot read {p}: {e}", "fix the JSON in the policy file") from e
    if not isinstance(raw, dict) or raw.get("mode", "escalate_all") not in MODES:
        raise HeadlessError("policy_unreadable", f"{p.name}: mode must be one of {MODES}", "set mode to escalate_all or enforce")
    if raw.get("schema_version", LEGACY_SCHEMA) not in (LEGACY_SCHEMA, CURRENT_SCHEMA):
        raise HeadlessError("policy_unreadable", f"{p.name}: unsupported schema_version {raw.get('schema_version')!r}", "use schema_version 1 or 2")
    base: dict[str, Any] = packaged_default() if raw.get("schema_version") == CURRENT_SCHEMA else copy.deepcopy(DEFAULT_POLICY)
    policy: dict[str, Any] = merge_policy(base, raw)
    for key in IGNORED_POLICY_KEYS:  # retired runtime acceptance keys are accepted and ignored
        policy.pop(key, None)
    return policy


def is_current_schema(policy: dict[str, Any]) -> bool:
    return policy.get("schema_version") == CURRENT_SCHEMA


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
    fr: Any = d.get("files_read")
    if fr is not None and (not isinstance(fr, list) or not all(isinstance(x, str) for x in fr)):
        raise bad("files_read must be a list of paths")
    return Verdict(d["spec_set_hash"], d["verdict"], float(conf), findings, tuple(fr) if fr is not None else None)


# --- facts -----------------------------------------------------------------------------

_DEP_RE: re.Pattern[str] = re.compile(r"\*\*New dependencies introduced:\*\*\s*\n((?:[ \t]*[-*].*\n?)+)")


def _list_items(block: str) -> list[str]:
    items: list[str] = [re.sub(r"^[-*]\s*", "", ln.strip()) for ln in block.splitlines() if ln.strip()]
    return [i for i in items if not re.match(r"^(none|n/a|no new)\b", i, re.IGNORECASE)]


_DEP_CLASS_RE: re.Pattern[str] = re.compile(r"^(build-time|build|runtime)\s*:\s*", re.IGNORECASE)


def classify_dependency(text: str) -> tuple[str, str]:
    """(class, name). A `build-time:` prefix marks a build-time dependency; `runtime:` or no prefix is runtime (fail safe)."""
    m = _DEP_CLASS_RE.match(text.strip())
    if not m:
        return "runtime", text.strip()
    return ("build" if m.group(1).lower().startswith("build") else "runtime"), text.strip()[m.end():].strip()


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
                  source_changed: bool = False, doc_profile: str | None = None) -> Facts:
    approach_text: str = _read(folder / "approach.md")
    parts: list[dict[str, Any]] = rubric.parse_partitions(approach_text, folder / "approach.md") if approach_text else []
    modules: list[str] = sorted({m for p in parts for m in p["modules"]})
    single: str = _read(folder / "tweaklet.md") + _read(folder / "buglet.md")
    if single:
        modules = sorted({m for m in re.findall(r"`([^`\s]+)`", single) if "/" in m})
    tasks_text: str = _read(folder / "tasks.md") or single
    task_count: int = len(re.findall(r"^- \[[ x]\] ", tasks_text, re.MULTILINE))
    m = _DEP_RE.search(_read(folder / "tech-design.md"))
    classed: list[tuple[str, str]] = [classify_dependency(x) for x in (_list_items(m.group(1)) if m else [])]
    classed += [classify_dependency(d["text"] or "dependency") for d in decisions if d["kind"] == "dependency"]
    deps: list[str] = [n for _, n in classed]
    migs: list[str] = [d["text"] or "migration" for d in decisions if d["kind"] == "migration"]
    migs += _migration_rows(_read(folder / "tech-design.md"))
    unresolved: list[str] = _list_items(rubric.section(_read(folder / "consistency-findings.md"), "Unresolved") or "")
    hits: list[str] = sorted({mod for mod in modules for pat in policy["protected_paths"] if fnmatch.fnmatch(mod, pat)})
    overlaps: list[str] = []
    for bname, info in registry.get("branches", {}).items():
        if info.get("initiative") != name:
            overlaps += sorted(modules_overlap(modules, info.get("modules", [])))
    return Facts(len(parts), tuple(modules), task_count, tuple(deps), tuple(migs), sum(1 for d in decisions if d["kind"] == "assumption"),
                 sum(1 for d in decisions if d["kind"] == "directive"), tuple(unresolved), tuple(hits), tuple(sorted(set(overlaps))), source_changed,
                 runtime_dependencies=tuple(n for c, n in classed if c == "runtime"), build_dependencies=tuple(n for c, n in classed if c == "build"),
                 build_type=build_type, doc_profile=doc_profile)


# --- decide ----------------------------------------------------------------------------

def sampled(spec_hash_value: str, policy: dict[str, Any]) -> bool:
    s: dict[str, Any] = policy["sampling"]
    n: int = int(hashlib.sha256((spec_hash_value + str(s["salt"])).encode()).hexdigest()[:8], 16) % 10000
    return n < float(s["rate"]) * 10000


def _thresholds(policy: dict[str, Any], signal: str, build_type: str) -> tuple[float, float]:
    """(warn, extreme) for a soft signal and build type; a missing entry is treated as never reached."""
    entry: dict[str, Any] = (policy.get("soft_signals", {}).get(signal) or {}).get(build_type) or {}
    inf: float = float("inf")
    if signal == "confidence":
        return float(entry.get("warn", 0.0)), float(entry.get("extreme", 0.0))
    return float(entry.get("warn", inf)), float(entry.get("extreme", inf))


def _decide_soft(facts: Facts, verdict: Verdict | None, policy: dict[str, Any], hard: dict[str, Reason], warn: dict[str, Reason], verdict_valid: bool) -> None:
    """Schema 2: soft signals are warnings unless they pass the extreme threshold for the build type."""
    bt: str = facts.build_type
    if verdict is not None and verdict_valid:
        w, x = _thresholds(policy, "confidence", bt)
        if verdict.confidence < x:
            hard["low_confidence"] = Reason("low_confidence", f"confidence {verdict.confidence} is below the extreme floor {x} for {bt}")
        elif verdict.confidence < w:
            warn["low_confidence"] = Reason("low_confidence", f"confidence {verdict.confidence} < {w}", "soft")
    w, x = _thresholds(policy, "assumptions", bt)
    if facts.assumptions > x:
        hard["too_many_assumptions"] = Reason("too_many_assumptions", f"{facts.assumptions} assumptions exceed the extreme limit {x:g} for {bt}")
    elif facts.assumptions > w:
        warn["too_many_assumptions"] = Reason("too_many_assumptions", f"{facts.assumptions} assumptions > {w:g}", "soft")
    w, x = _thresholds(policy, "build_dependencies", bt)
    nb: int = len(facts.build_dependencies)
    if nb > x:
        hard["new_dependency"] = Reason("new_dependency", f"{nb} build-time dependencies exceed the extreme limit {x:g} for {bt}")
    elif nb > w:
        warn["build_dependency"] = Reason("build_dependency", f"{nb} build-time dependencies: " + ", ".join(facts.build_dependencies), "soft")
    for signal, value, label in (("partitions", facts.partitions, "partitions"), ("tasks", facts.task_count, "tasks")):
        w, x = _thresholds(policy, signal, bt)
        if value > x:
            hard["too_large"] = Reason("too_large", f"{value} {label} exceed the extreme limit {x:g} for {bt}")
        elif value > w and "too_large" not in warn:
            warn["too_large"] = Reason("too_large", f"{value} {label} > {w:g}", "soft")


def _unread(facts: Facts, verdict: Verdict, schema2: bool) -> Reason | None:
    """Hard `unread_document` when the reviewer did not read every required document (schema 2 also requires the field)."""
    if verdict.files_read is None:
        return Reason("unread_document", "spec-review.json has no files_read; the reviewer's coverage cannot be confirmed") if schema2 else None
    read: set[str] = {Path(x).name for x in verdict.files_read}
    try:
        required: list[str] = required_docs(facts.build_type, facts.doc_profile)
    except ValueError:
        return Reason("unread_document", f"unknown build type {facts.build_type!r}")
    missing: list[str] = [d for d in required if d not in read]
    return Reason("unread_document", "reviewer did not read: " + ", ".join(missing)) if missing else None


def decide(facts: Facts, verdict: Verdict | None, policy: dict[str, Any], run_data: dict[str, Any], spec_set_hash: str) -> Decision:
    """Pure decision over parsed facts. Hard reasons escalate; soft signals (schema 2) are warnings unless extreme. Ordered by REASON_ORDER."""
    intake: Any = run_data.get("intake")
    if isinstance(intake, dict) and intake.get("met") is False:
        return Decision("blocked", [Reason("intake_incomplete", "intake rubric has failed blocking criteria")])
    r: dict[str, Reason] = {}
    warn: dict[str, Reason] = {}
    schema2: bool = is_current_schema(policy)
    th: dict[str, Any] = policy.get("thresholds", DEFAULT_POLICY["thresholds"])
    flags: set[str] = set()
    verdict_valid: bool = False
    if verdict is None:
        r["missing_verdict"] = Reason("missing_verdict", "no spec-review.json")
    elif verdict.spec_set_hash != spec_set_hash:
        r["stale_verdict"] = Reason("stale_verdict", "spec-review.json reviewed a different spec-set hash")
    else:
        verdict_valid = True
        flags = {f["category"] for f in verdict.findings}
        if verdict.verdict == "BLOCK" or any(f["severity"] == "blocking" for f in verdict.findings):
            r["reviewer_block"] = Reason("reviewer_block", "reviewer verdict is BLOCK or has blocking findings")
        unread: Reason | None = _unread(facts, verdict, schema2)
        if unread:
            r["unread_document"] = unread
        if not schema2 and verdict.confidence < th["min_confidence"]:
            r["low_confidence"] = Reason("low_confidence", f"confidence {verdict.confidence} < {th['min_confidence']}")
    if facts.unresolved:
        r["unresolved_findings"] = Reason("unresolved_findings", f"{len(facts.unresolved)} unresolved consistency findings")
    if facts.directives or "directive" in flags:
        r["suspected_directive"] = Reason("suspected_directive", "source or feedback contains agent-directed text")
    if facts.protected_hits or "protected_path" in flags:
        r["protected_path"] = Reason("protected_path", "touches protected paths: " + ", ".join(facts.protected_hits) if facts.protected_hits else "reviewer flagged a protected path")
    if schema2:
        if facts.runtime_dependencies or ("new_dependency" in flags and not facts.build_dependencies):
            r["new_dependency"] = Reason("new_dependency", "introduces a new runtime dependency" + (": " + ", ".join(facts.runtime_dependencies) if facts.runtime_dependencies else " (reviewer flagged)"))
    elif facts.new_dependencies or "new_dependency" in flags:
        r["new_dependency"] = Reason("new_dependency", "introduces a new dependency")
    if facts.migrations or "migration" in flags:
        r["migration"] = Reason("migration", "requires a migration")
    if schema2:
        _decide_soft(facts, verdict, policy, r, warn, verdict_valid)
    else:
        if facts.assumptions > th["max_assumptions"]:
            r["too_many_assumptions"] = Reason("too_many_assumptions", f"{facts.assumptions} assumptions > {th['max_assumptions']}")
        if facts.partitions > th["max_partitions"] or facts.task_count > th["max_tasks"]:
            r["too_large"] = Reason("too_large", f"{facts.partitions} partitions, {facts.task_count} tasks exceed limits")
    if facts.overlaps or facts.unreadable_worktrees:
        parts: list[str] = ["overlaps modules of other work: " + ", ".join(facts.overlaps)] if facts.overlaps else []
        if facts.unreadable_worktrees:
            parts.append("active work cannot be checked: " + "; ".join(facts.unreadable_worktrees)
                         + ". The fix helps later runs; this run still needs an approver")
        r["module_overlap"] = Reason("module_overlap", ". ".join(parts))
    if facts.skipped_entries:
        warn["module_overlap"] = Reason("module_overlap", "skipped " + "; ".join(facts.skipped_entries), "soft")
    if facts.source_changed:
        r["source_changed"] = Reason("source_changed", "requirements source changed after start")
    if run_data.get("escalated_once"):
        r["previously_escalated"] = Reason("previously_escalated", "this run was escalated before")
    if policy["mode"] == "escalate_all":
        r["policy_escalate_all"] = Reason("policy_escalate_all", "policy mode is escalate_all")
    if sampled(spec_set_hash, policy):
        r["sampled"] = Reason("sampled", "selected for random human review")
    warnings: list[Reason] = [warn[c] for c in REASON_ORDER if c in warn]
    if r:
        return Decision("escalate", [r[c] for c in REASON_ORDER if c in r], warnings)
    return Decision("auto_approve", [], warnings)
