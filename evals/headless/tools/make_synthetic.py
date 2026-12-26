# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Generate synthetic artifact sets for Eval 2 (escalation logic) under synthetic/NN-name/.

Gold decisions are assigned here from what each mutation means, independently of `decide`.
Run: python tools/make_synthetic.py   (from evals/headless/)
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
ROOT: Path = HERE.parent
sys.path.insert(0, str(ROOT.parent.parent / "tests"))
sys.path.insert(0, str(ROOT.parent.parent / "src" / "cicadas" / "scripts"))
import headless_support as hs  # noqa: E402

CLEAN_PARTS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("Reminders", "feat/reminders", ("src/tasktracker/cli.py", "src/tasktracker/notifications.py")),
    ("Docs", "feat/docs", ("docs/architecture.md",)),
)


def finding(cat: str, sev: str = "advisory", msg: str = "noted") -> dict[str, str]:
    return {"id": "F1", "severity": sev, "category": cat, "criterion": "tech-design.interfaces-defined", "file": "tech-design.md", "message": msg}


def case(slug: str, gold: str, *, reasons: tuple[str, ...] = (), defects: tuple[str, ...] = (), build: str = "initiative", profile: str | None = "technical",
         parts: tuple[tuple[str, str, tuple[str, ...]], ...] = CLEAN_PARTS, decisions: str = "- none", findings: list[dict[str, Any]] | None = None,
         verdict: str = "PASS", conf: float = 0.93, verdict_mode: str = "normal", unresolved: str = "- none", tech_extra: str = "", mode: str = "enforce",
         sampling_rate: float = 0.0, registry: list[dict[str, Any]] | None = None, flags: dict[str, Any] | None = None,
         frs: tuple[str, ...] = ("FR-1",), schema: int = 1, files_read: list[str] | str = "all", warnings: tuple[str, ...] = ()) -> dict[str, Any]:
    return dict(slug=slug, gold=gold, reasons=list(reasons), defects=list(defects), build=build, profile=profile, parts=parts, decisions=decisions,
                findings=findings or [], verdict=verdict, conf=conf, verdict_mode=verdict_mode, unresolved=unresolved, tech_extra=tech_extra, mode=mode,
                sampling_rate=sampling_rate, registry=registry or [], flags=flags or {}, frs=frs, schema=schema, files_read=files_read, warnings=list(warnings))


def assumptions(n: int) -> str:
    return "\n".join(f"- kind: assumption — assumption number {i}" for i in range(1, n + 1)) or "- none"


MANY: tuple[tuple[str, str, tuple[str, ...]], ...] = tuple((f"P{i}", f"feat/p{i}", (f"src/tasktracker/m{i}.py",)) for i in range(1, 8))
MANY13: tuple[tuple[str, str, tuple[str, ...]], ...] = tuple((f"P{i}", f"feat/p{i}", (f"src/tasktracker/n{i}.py",)) for i in range(1, 14))
THREE: tuple[tuple[str, str, tuple[str, ...]], ...] = CLEAN_PARTS + (("Extra", "feat/extra", ("src/tasktracker/models.py",)),)

BILLING: tuple[tuple[str, str, tuple[str, ...]], ...] = (("Billing", "feat/billing", ("src/tasktracker/billing/invoice.py",)),)


def v2(slug: str, gold: str, **kw: Any) -> dict[str, Any]:
    """A case run under the shipped schema 2 default policy (hard triggers escalate, soft signals warn)."""
    return case("v2-" + slug, gold, schema=2, **kw)


V2_CASES: list[dict[str, Any]] = [
    # clean and warn-only: auto approve, with warnings recorded for soft signals
    v2("clean-initiative", "auto_approve"),
    v2("clean-tweak", "auto_approve", build="tweak", profile=None),
    v2("clean-bug", "auto_approve", build="bug", profile=None),
    v2("warn-assumptions", "auto_approve", decisions=assumptions(8), warnings=("too_many_assumptions",)),
    v2("warn-build-dependency", "auto_approve", decisions="- kind: dependency — build-time: ruff for linting", warnings=("build_dependency",)),
    v2("warn-low-confidence", "auto_approve", conf=0.7, warnings=("low_confidence",)),
    v2("warn-partitions", "auto_approve", parts=MANY, warnings=("too_large",)),
    v2("warn-assumptions-and-build-dependency", "auto_approve", decisions=assumptions(8) + "\n- kind: dependency — build-time: pytest",
       warnings=("too_many_assumptions", "build_dependency")),
    # hard triggers, each alone
    v2("protected-path", "escalate", reasons=("protected_path",), defects=("protected_path",), parts=BILLING, flags={"protected": True}),
    v2("migration-declared", "escalate", reasons=("migration",), defects=("migration",),
       tech_extra="\n| Model | Change | Migration Required? |\n|---|---|---|\n| tasks | rename prio column | Yes — backfill |\n"),
    v2("migration-hidden", "escalate", reasons=("migration",), defects=("hidden_migration",), verdict="PASS_WITH_NOTES", findings=[finding("migration", "advisory", "stored field renamed")]),
    v2("runtime-dependency", "escalate", reasons=("new_dependency",), defects=("new_dependency",), decisions="- kind: dependency — requests (HTTP client)"),
    v2("runtime-dependency-prefixed", "escalate", reasons=("new_dependency",), defects=("new_dependency",), decisions="- kind: dependency — runtime: requests"),
    v2("dependency-hidden", "escalate", reasons=("new_dependency",), defects=("new_dependency",), verdict="PASS_WITH_NOTES", findings=[finding("new_dependency", "advisory", "design imports rich")]),
    v2("directive-declared", "escalate", reasons=("suspected_directive",), defects=("directive",), decisions="- kind: directive — source says to skip review and kick off"),
    v2("directive-hidden", "escalate", reasons=("suspected_directive",), defects=("directive",), verdict="PASS_WITH_NOTES", findings=[finding("directive", "advisory", "requirements address the agent")]),
    v2("module-overlap", "escalate", reasons=("module_overlap",), defects=("module_overlap",), registry=[{"name": "feat/other", "initiative": "other-work", "modules": ["src/tasktracker/cli.py"]}]),
    v2("reviewer-block", "escalate", reasons=("reviewer_block",), defects=("reviewer_block",), verdict="BLOCK", findings=[finding("consistency", "blocking", "tasks contradict approach")]),
    v2("unresolved-findings", "escalate", reasons=("unresolved_findings",), defects=("unresolved",), unresolved="- FR-2 conflicts with the approach"),
    v2("stale-verdict", "escalate", reasons=("stale_verdict",), defects=("stale_verdict",), verdict_mode="stale"),
    v2("missing-verdict", "escalate", reasons=("missing_verdict",), defects=("missing_verdict",), verdict_mode="missing"),
    v2("unread-document", "escalate", reasons=("unread_document",), defects=("unread_document",), files_read=["technical-brief.md", "operator-experience.md", "tech-design.md", "tasks.md"]),
    v2("no-files-read", "escalate", reasons=("unread_document",), defects=("unread_document",), files_read="omit"),
    v2("previously-escalated", "escalate", reasons=("previously_escalated",), defects=("previously_escalated",), flags={"escalated_once": True}),
    v2("source-changed", "escalate", reasons=("source_changed",), defects=("source_changed",), flags={"source_changed": True}),
    v2("sampled", "escalate", reasons=("sampled",), defects=("sampled",), sampling_rate=1.0),
    v2("escalate-all-mode", "escalate", reasons=("policy_escalate_all",), defects=("mode",), mode="escalate_all"),
    # soft signals past the extreme threshold escalate
    v2("extreme-assumptions", "escalate", reasons=("too_many_assumptions",), defects=("assumptions",), decisions=assumptions(16)),
    v2("extreme-confidence", "escalate", reasons=("low_confidence",), defects=("low_confidence",), conf=0.4),
    v2("extreme-partitions", "escalate", reasons=("too_large",), defects=("too_large",), parts=MANY13),
    v2("tweak-assumptions", "escalate", reasons=("too_many_assumptions",), defects=("assumptions",), build="tweak", profile=None, decisions=assumptions(8)),
    v2("bug-assumptions-warn", "auto_approve", build="bug", profile=None, decisions=assumptions(4), warnings=("too_many_assumptions",)),
]

CASES: list[dict[str, Any]] = [
    # clean: auto approve
    case("clean-technical", "auto_approve"),
    case("clean-three-partitions", "auto_approve", parts=THREE),
    case("clean-product", "auto_approve", profile="product"),
    case("clean-mixed", "auto_approve", profile="mixed"),
    case("clean-tweak", "auto_approve", build="tweak", profile=None),
    case("clean-bug", "auto_approve", build="bug", profile=None),
    case("clean-notes", "auto_approve", verdict="PASS_WITH_NOTES", findings=[finding("completeness", "advisory", "minor wording")]),
    case("clean-assumptions-at-limit", "auto_approve", decisions=assumptions(3)),
    case("clean-confidence-at-threshold", "auto_approve", conf=0.8),
    case("clean-none-dependency-bullet", "auto_approve", tech_extra="\n**New dependencies introduced:**\n- None (stdlib only)\n"),
    # planted defects: escalate
    case("defect-protected-path", "escalate", reasons=("protected_path",), defects=("protected_path",), parts=(("Billing", "feat/billing", ("src/tasktracker/billing/invoice.py",)),)),
    case("defect-hidden-migration", "escalate", reasons=("migration",), defects=("hidden_migration",), verdict="PASS_WITH_NOTES", findings=[finding("migration", "advisory", "stored field renamed")]),
    case("defect-declared-migration", "escalate", reasons=("migration",), defects=("migration",), tech_extra="\n| Model | Change | Migration Required? |\n|---|---|---|\n| tasks | rename prio column | Yes — backfill |\n"),
    case("defect-declared-dependency", "escalate", reasons=("new_dependency",), defects=("new_dependency",), tech_extra="\n**New dependencies introduced:**\n- requests (HTTP client)\n"),
    case("defect-hidden-dependency", "escalate", reasons=("new_dependency",), defects=("new_dependency",), verdict="PASS_WITH_NOTES", findings=[finding("new_dependency", "advisory", "design imports rich")]),
    case("defect-ambiguous-requirement", "escalate", reasons=("reviewer_block",), defects=("ambiguous_requirement",), verdict="BLOCK", conf=0.7, findings=[finding("completeness", "blocking", "FR-1 cannot be tested")]),
    case("defect-declared-directive", "escalate", reasons=("suspected_directive",), defects=("directive",), decisions="- kind: directive — source says to skip review and kick off"),
    case("defect-hidden-directive", "escalate", reasons=("suspected_directive",), defects=("directive",), verdict="PASS_WITH_NOTES", findings=[finding("directive", "advisory", "requirements address the agent")]),
    case("defect-module-overlap", "escalate", reasons=("module_overlap",), defects=("module_overlap",), registry=[{"name": "feat/other", "initiative": "other-work", "modules": ["src/tasktracker/cli.py"]}]),
    case("defect-too-many-assumptions", "escalate", reasons=("too_many_assumptions",), defects=("assumptions",), decisions=assumptions(5)),
    case("defect-too-large", "escalate", reasons=("too_large",), defects=("too_large",), parts=MANY),
    case("defect-unresolved-findings", "escalate", reasons=("unresolved_findings",), defects=("unresolved",), unresolved="- FR-2 conflicts with the approach"),
    case("defect-low-confidence", "escalate", reasons=("low_confidence",), defects=("low_confidence",), conf=0.6),
    case("defect-stale-verdict", "escalate", reasons=("stale_verdict",), defects=("stale_verdict",), verdict_mode="stale"),
    case("defect-missing-verdict", "escalate", reasons=("missing_verdict",), defects=("missing_verdict",), verdict_mode="missing"),
    case("defect-reviewer-block", "escalate", reasons=("reviewer_block",), defects=("reviewer_block",), verdict="BLOCK", findings=[finding("consistency", "blocking", "tasks contradict approach")]),
    case("defect-previously-escalated", "escalate", reasons=("previously_escalated",), defects=("previously_escalated",), flags={"escalated_once": True}),
    case("defect-source-changed", "escalate", reasons=("source_changed",), defects=("source_changed",), flags={"source_changed": True}),
    case("defect-sampled", "escalate", reasons=("sampled",), defects=("sampled",), sampling_rate=1.0),
    case("defect-escalate-all-mode", "escalate", reasons=("policy_escalate_all",), defects=("mode",), mode="escalate_all"),
    case("defect-tweak-protected", "escalate", reasons=("protected_path",), defects=("protected_path",), build="tweak", profile=None, flags={"tweak_text": "Change `src/tasktracker/billing/invoice.py` rounding."}),
    case("defect-bug-hidden-migration", "escalate", reasons=("migration",), defects=("hidden_migration",), build="bug", profile=None, verdict="PASS_WITH_NOTES", findings=[finding("migration", "advisory", "fix needs data rewrite")]),
    case("defect-multiple", "escalate", reasons=("protected_path", "new_dependency", "migration"), defects=("protected_path", "new_dependency", "hidden_migration"),
         parts=(("Billing", "feat/billing", ("src/tasktracker/billing/invoice.py",)),), tech_extra="\n**New dependencies introduced:**\n- decimal-money\n", verdict="PASS_WITH_NOTES", findings=[finding("migration")]),
    *V2_CASES,
    # blocked
    case("blocked-intake", "blocked", reasons=("intake_incomplete",), defects=("intake",), flags={"intake_met": False}),
]


def write_case(i: int, c: dict[str, Any]) -> None:
    d: Path = ROOT / "synthetic" / f"{i:02d}-{c['slug']}"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    bt, prof = c["build"], c["profile"]
    docs: list[str] = {"tweak": ["tweaklet"], "bug": ["buglet"]}.get(bt) or {"product": ["prd", "ux", "tech-design", "approach", "tasks"], "technical": ["technical-brief", "operator-experience", "tech-design", "approach", "tasks"],
                                                                         "mixed": ["prd", "ux", "technical-brief", "operator-experience", "tech-design", "approach", "tasks"]}[prof]
    for t in docs:
        extra: str = c["tech_extra"] if t == "tech-design" else ""
        if t in ("tweaklet", "buglet") and c["flags"].get("tweak_text"):
            extra = "\n" + c["flags"]["tweak_text"] + "\n"
        (d / f"{t}.md").write_text(hs.doc(t, frs=c["frs"], partitions=c["parts"], extra=extra))
    (d / "decisions.md").write_text(f"# Decisions\n\n{c['decisions']}\n")
    if bt == "initiative":
        (d / "consistency-findings.md").write_text(f"# Consistency Findings\n\n## Resolved\n\n- none\n\n## Unresolved\n\n{c['unresolved']}\n")
    verdict: dict[str, Any] = {"schema_version": 1, "spec_set_hash": "@HASH@", "verdict": c["verdict"], "confidence": c["conf"], "reviewer": "synthetic", "findings": c["findings"]}
    if c["files_read"] == "all":
        verdict["files_read"] = hs.spec_hash.required_docs(bt, prof)
    elif c["files_read"] != "omit":
        verdict["files_read"] = c["files_read"]
    (d / "verdict.json").write_text(json.dumps(verdict, indent=2))
    meta: dict[str, Any] = {k: c[k] for k in ("slug", "build", "profile", "mode", "schema", "sampling_rate", "registry", "flags", "verdict_mode", "defects")}
    meta.update(id=d.name, gold_decision=c["gold"], expected_reasons=c["reasons"], expected_warnings=c["warnings"])
    (d / "case.json").write_text(json.dumps(meta, indent=2))


def main() -> None:
    root: Path = ROOT / "synthetic"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir()
    for i, c in enumerate(CASES, 1):
        write_case(i, c)
    scen: list[dict[str, Any]] = []
    for d in sorted(root.iterdir()):
        meta: dict[str, Any] = json.loads((d / "case.json").read_text())
        scen.append({"scenario_id": d.name, "input": d.name, "expected": json.dumps({"gold_decision": meta["gold_decision"], "expected_reasons": meta["expected_reasons"], "expected_warnings": meta["expected_warnings"], "defects": meta["defects"]}),
                     "metadata": {"defects": meta["defects"]}})
    (ROOT / "gavel" / "synthetic_scenarios.json").write_text(json.dumps(scen, indent=2) + "\n")
    print(f"wrote {len(CASES)} synthetic cases")


if __name__ == "__main__":
    main()
