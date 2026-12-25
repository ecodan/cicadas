# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Helpers for headless tests: valid document generators, a scripted FakeAgent and FakeReviewer."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
from typing import Any

import headless
import spec_hash

FM: str = """---
summary: "{t}"
phase: "x"
when_to_load:
  - "when"
depends_on:
  - "none"
modules:
  - "src/a.py"
index:
  a: "## A"
next_section: "done"
---
"""
PROGRESS: str = "## Progress\n\n- [x] Everything\n\n"

SECTIONS: dict[str, list[str]] = {
    "prd": ["Executive Summary", "Success Criteria", "User Journeys", "Scope", "Functional Requirements", "Non-Functional Requirements"],
    "ux": ["Design Goals & Constraints", "Key User Flows", "UI States"],
    "technical-brief": ["Problem Statement", "Goals and Non-Goals", "Affected Modules", "Success Criteria", "Functional Requirements and Acceptance Criteria", "Risks and Rollback", "Observability and Testing Expectations"],
    "operator-experience": ["Operator Goals and Constraints", "Affected Surfaces", "Operator Flows", "States and Feedback"],
    "tech-design": ["Overview & Context", "Tech Stack & Dependencies", "Project / Module Structure", "Architecture Decisions (ADRs)", "Data Models", "API & Interface Design", "Implementation Patterns & Conventions", "Security & Performance", "Implementation Sequence"],
}


def doc(doc_type: str, *, frs: tuple[str, ...] = ("FR-1",), partitions: tuple[tuple[str, str, tuple[str, ...]], ...] = (("Core", "feat/core", ("src/a.py",)),),
        extra: str = "") -> str:
    """A document that satisfies every deterministic criterion of its rubric."""
    if doc_type in SECTIONS:
        body: str = FM.format(t=doc_type) + f"\n# {doc_type}\n\n" + PROGRESS
        for h in SECTIONS[doc_type]:
            body += f"## {h}\n\nContent for {h}.\n\n"
            if h == "Functional Requirements and Acceptance Criteria":
                for fr in frs:
                    body += f"### {fr}: Thing\n\n- **Requirement:** do it.\n- **Acceptance criteria:**\n  - it works.\n\n"
        return body + extra
    if doc_type == "approach":
        body = FM.format(t="approach") + "\n# Approach\n\n## Strategy\n\nDo it in order.\n\n## Partitions (Feature Branches)\n\n"
        for i, (title, branch, mods) in enumerate(partitions, 1):
            body += f"### Partition {i}: {title} → `{branch}`\n**Modules**: " + ", ".join(f"`{m}`" for m in mods) + "\n**Scope**: stuff.\n\n"
        return body + "## Sequencing\n\nLinear.\n\n## Risks & Mitigations\n\nNone.\n" + extra
    if doc_type == "tasks":
        body = FM.format(t="tasks") + "\n# Tasks\n\n"
        n: int = 1
        for _, branch, _ in partitions:
            body += f"## Partition: {branch}\n\n"
            for fr in frs:
                body += f"- [ ] Implement {fr} <!-- id: {n} -->\n"
                n += 1
            body += "\n"
        return body + extra
    if doc_type == "tweaklet":
        return "# Tweaklet: t\n\n## Intent\n\nChange a label.\n\n## Proposed Change\n\nEdit one string.\n\n## Tasks\n- [ ] Implement tweak <!-- id: 10 -->\n" + extra
    if doc_type == "buglet":
        return "# Buglet: b\n\n## Problem Description\n\nCrash.\n\n## Reproduction Steps\n\n1. Run it.\n\n## Proposed Fix\n\nGuard the input.\n\n## Tasks\n- [ ] Implement fix <!-- id: 1 -->\n" + extra
    if doc_type == "consistency-findings":
        return "# Consistency Findings\n\n## Resolved\n\n- none\n\n## Unresolved\n\n- none\n" + extra
    if doc_type == "decisions":
        return "# Decisions\n\n- none\n" + extra
    raise ValueError(doc_type)


def intake(source_hash: str, fail: tuple[str, ...] = ()) -> dict[str, Any]:
    ids: list[str] = ["states-a-goal", "has-acceptance-signal", "identifies-affected-area", "no-contradiction"]
    return {"schema_version": 1, "source_hash": source_hash, "met": not fail,
            "criteria": [{"id": f"requirements-intake.{i}", "severity": "blocking", "pass": i not in fail, "note": "", **({} if i not in fail else {"question": f"Please clarify {i}?"})} for i in ids]}


def run_cli(*argv: str) -> tuple[int, dict[str, Any]]:
    """Run `headless <argv> --json` in-process; returns (exit code, parsed stdout JSON)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code: int = headless.main([*argv, "--json"])
    text: str = out.getvalue().strip()
    return code, json.loads(text) if text else {}


class FakeAgent:
    """Drives `next`/`check` by writing the valid document each step asks for."""

    def __init__(self, folder: Path, name: str, **doc_opts: Any) -> None:
        self.folder: Path = folder
        self.name: str = name
        self.opts: dict[str, Any] = doc_opts

    def write_step(self, payload: dict[str, Any]) -> None:
        step: str = payload["step"]
        if step == "intake":
            src = json.loads((self.folder / "run.json").read_text())["source"]["sha256"]
            (self.folder / "intake.json").write_text(json.dumps(intake(src)))
        elif step.startswith("draft:"):
            d: str = step[6:]
            (self.folder / d).write_text(doc(d[:-3], **self.opts))
            (self.folder / "decisions.md").write_text(doc("decisions"))
        elif step == "consistency":
            (self.folder / "consistency-findings.md").write_text(doc("consistency-findings"))
            (self.folder / "decisions.md").write_text(doc("decisions"))
        elif step == "revise":
            pass

    def drive(self, max_steps: int = 30) -> tuple[int, dict[str, Any]]:
        code: int = 0
        res: dict[str, Any] = {}
        for _ in range(max_steps):
            code, nxt = run_cli("next", self.name)
            if nxt.get("step") in ("drafting_complete", "awaiting_review", "blocked") or code != 0:
                return code, nxt
            self.write_step(nxt)
            code, res = run_cli("check", self.name)
            if code != 0:
                return code, res
        return code, res


def write_verdict(folder: Path, verdict: str = "PASS", confidence: float = 0.9, findings: list[dict[str, Any]] | None = None, build_type: str = "initiative",
                  profile: str | None = "technical", hash_override: str | None = None) -> None:
    h: str = hash_override or spec_hash.compute(folder, build_type, profile)
    (folder / "spec-review.json").write_text(json.dumps({"schema_version": 1, "spec_set_hash": h, "verdict": verdict, "confidence": confidence,
                                                         "reviewer": "fake", "findings": findings or [],
                                                         "files_read": spec_hash.required_docs(build_type, profile)}))
