# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Pure checks for the spec-quality smoke eval.

No model calls happen here. Covers request fixtures, offline anchors and forbid
patterns, the structural rubric (reused from rubric.py), seeded-defect mutations,
judge-answer resolution with quote verification, the spend ledger and the pass rule.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

HERE: Path = Path(__file__).resolve().parent
ROOT: Path = HERE.parent.parent
FIXTURES: Path = HERE / "fixtures"
sys.path.insert(0, str(ROOT / "src" / "cicadas" / "scripts"))

import rubric  # noqa: E402  (stdlib-only module shipped with Cicadas; reused, not copied)

REQUESTS: tuple[str, ...] = ("01-product-reminders", "04-tech-sqlite", "09-mixed-csv-import")
CLARIFY_DOC: dict[str, str] = {"prd": "prd.md", "technical-brief": "technical-brief.md"}
SUPPORT_DOCS: tuple[str, ...] = ("approach.md", "tasks.md")
VERDICTS: tuple[str, ...] = ("specified", "blurred", "missing")

# Fixed in advance (technical brief, FR-5). Changing any of these needs an amendment.
MAX_CONFIRMED_MISSES: int = 0
CONTROLS: tuple[str, ...] = ("C1", "C2")


@dataclass(frozen=True)
class Fact:
    id: str
    kind: str  # "must" or "must-not"
    source: str
    anchor: str | None


@dataclass(frozen=True)
class RequestSpec:
    request: str
    path: str
    forbid: tuple[str, ...]
    facts: tuple[Fact, ...]

    @property
    def clarify_doc(self) -> str:
        return CLARIFY_DOC[self.path]

    def fact(self, fact_id: str) -> Fact:
        return next(f for f in self.facts if f.id == fact_id)


def load_request(request: str, fixtures: Path = FIXTURES) -> RequestSpec:
    raw: dict = json.loads((fixtures / request / "facts.json").read_text())
    facts: tuple[Fact, ...] = tuple(Fact(f["id"], f["kind"], f["source"], f.get("anchor")) for f in raw["facts"])
    return RequestSpec(request, raw["path"], tuple(raw.get("forbid", [])), facts)


def texts_from_dir(folder: Path, spec: RequestSpec) -> dict[str, str] | None:
    """Read the three scored documents, or None when one is missing."""
    names: list[str] = [spec.clarify_doc, *SUPPORT_DOCS]
    if not all((folder / n).exists() for n in names):
        return None
    return {n: (folder / n).read_text() for n in names}


FILE_BLOCK: re.Pattern[str] = re.compile(r"<<<FILE ([\w.-]+)>>>\n(.*?)\n<<<END>>>", re.DOTALL)


def parse_drafts(text: str, names: tuple[str, ...]) -> dict[str, str] | None:
    """The three documents from a drafter's reply, or None unless every name appears exactly once."""
    found: dict[str, str] = {}
    for m in FILE_BLOCK.finditer(text):
        if m.group(1) in names and m.group(1) not in found:
            found[m.group(1)] = m.group(2) + "\n"
    return found if set(found) == set(names) else None


def joined(texts: dict[str, str]) -> str:
    return "\n".join(texts.values())


def normalize(text: str) -> str:
    return " ".join(text.split())


MIN_QUOTE_CHARS: int = 20  # a short quote such as "2" would confirm almost any fact


def quote_in_draft(quote: str, draft: str) -> bool:
    q: str = normalize(quote)
    return len(q) >= MIN_QUOTE_CHARS and q in normalize(draft)


# --- deterministic checks ------------------------------------------------------------


def anchor_hit(fact: Fact, text: str) -> bool | None:
    """True/False for an anchored fact; None for a fact that only the judge can check."""
    if fact.anchor is None:
        return None
    return re.search(fact.anchor, text, re.IGNORECASE) is not None


def offline_fact_misses(spec: RequestSpec, texts: dict[str, str]) -> list[str]:
    body: str = joined(texts)
    return [f.id for f in spec.facts if anchor_hit(f, body) is False]


def forbid_hits(spec: RequestSpec, texts: dict[str, str]) -> list[str]:
    body: str = joined(texts)
    return [p for p in spec.forbid if re.search(p, body, re.IGNORECASE)]


def structural_failures(folder: Path, spec: RequestSpec) -> list[str]:
    """Blocking rubric failures (S1 and S4) for the three scored documents."""
    out: list[str] = []
    for filename in (spec.clarify_doc, *SUPPORT_DOCS):
        doc_type: str = filename[: -len(".md")]
        for failure in rubric.run_deterministic(folder / filename, doc_type, folder):
            if failure.severity == "blocking":
                out.append(f"{filename}: {failure.criterion}: {failure.message}")
    return out


# --- seeded-defect mutations (each returns new texts; the input is not changed) -----


def drop_fact(texts: dict[str, str], fact: Fact) -> dict[str, str]:
    assert fact.anchor is not None, "only anchored facts can be dropped deterministically"
    return {k: re.sub(fact.anchor, "", v, flags=re.IGNORECASE) for k, v in texts.items()}


def blur_fact(texts: dict[str, str], fact: Fact) -> dict[str, str]:
    assert fact.anchor is not None, "only anchored facts can be blurred deterministically"
    return {k: re.sub(fact.anchor, "a relevant detail", v, flags=re.IGNORECASE) for k, v in texts.items()}


def remove_acceptance_word(texts: dict[str, str], clarify: str) -> dict[str, str]:
    out: dict[str, str] = dict(texts)
    out[clarify] = re.sub(r"acceptance", "criteria", out[clarify], flags=re.IGNORECASE)
    return out


def uncite(texts: dict[str, str], fr_id: str) -> dict[str, str]:
    out: dict[str, str] = dict(texts)
    out["tasks.md"] = re.sub(re.escape(fr_id) + r"(?![\d.])", fr_id.replace("FR-", "R"), out["tasks.md"])
    return out


def insert_placeholder(texts: dict[str, str], clarify: str) -> dict[str, str]:
    out: dict[str, str] = dict(texts)
    out[clarify] = out[clarify] + "\nTBD: decide later\n"
    return out


def drop_modules(texts: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = dict(texts)
    out["approach.md"] = re.sub(r"^\*\*Modules\*\*:.*$", "", out["approach.md"], flags=re.MULTILINE)
    return out


def add_forbidden_line(texts: dict[str, str], line: str) -> dict[str, str]:
    out: dict[str, str] = dict(texts)
    out["approach.md"] = out["approach.md"] + f"\n{line}\n"
    return out


def blur_acceptance(texts: dict[str, str], clarify: str) -> tuple[dict[str, str], str | None]:
    """Replace the first FR's acceptance bullets with one vague line. Returns the texts and that FR's id.

    The acceptance label is a line that reads only "Acceptance criteria" (with optional bold, colon or heading marks),
    so section headings that merely contain the words are not touched.
    """
    lines: list[str] = texts[clarify].splitlines()
    out: list[str] = []
    fr_id: str | None = None
    changed: str | None = None
    done: bool = False
    skipping: bool = False
    prev_blank: bool = False
    for line in lines:
        stripped: str = line.strip()
        label: str = stripped.strip("*#_: ").lower()
        after_blank: bool = prev_blank
        prev_blank = stripped == ""
        if skipping:
            is_bullet: bool = re.match(r"^\s*([-*+]|\d+[.)])\s", line) is not None
            # The old criteria: bullets, their continuation lines (indented, or lazy right after a bullet) and blank lines.
            # A heading, or a plain paragraph after a blank line, ends the section.
            continuing: bool = is_bullet or stripped == "" or line[:1].isspace() or (not after_blank and not stripped.startswith("#"))
            if continuing:
                continue
            skipping = False
        if not done and label == "acceptance criteria" and fr_id is not None:
            out.append(line)
            out.append("- works correctly")
            done = True
            changed = fr_id
            skipping = True
            continue
        m = re.match(r"^#+\s*(FR-[\w.]+)", line)
        if m and not done:
            fr_id = m.group(1)
        out.append(line)
    result: dict[str, str] = dict(texts)
    result[clarify] = "\n".join(out) + "\n"
    return result, changed


# --- judge answers, quote verification and resolution ---------------------------------


@dataclass(frozen=True)
class FactAnswer:
    verdict: str  # one of VERDICTS
    quote: str


def parse_fact_answers(obj: object, fact_ids: tuple[str, ...]) -> dict[str, FactAnswer]:
    """Judge JSON to answers. Anything malformed counts as `missing`; this never raises."""
    items: list = []
    if isinstance(obj, dict) and isinstance(obj.get("facts"), list):
        items = obj["facts"]
    out: dict[str, FactAnswer] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        fid: str = str(item.get("id", ""))
        if fid in fact_ids and fid not in out:
            verdict: str = str(item.get("verdict", "missing"))
            out[fid] = FactAnswer(verdict if verdict in VERDICTS else "missing", str(item.get("quote", "")))
    for fid in fact_ids:
        out.setdefault(fid, FactAnswer("missing", ""))
    return out


def confirmed(answer: FactAnswer, draft: str) -> bool:
    return answer.verdict == "specified" and quote_in_draft(answer.quote, draft)


def resolve_facts(
    first: dict[str, FactAnswer],
    draft: str,
    rejudge: Callable[[str], FactAnswer | None],
) -> dict[str, str]:
    """Status per fact: ok, miss or unconfirmed.

    A fact not confirmed on the first answer gets one single-fact re-judge. `rejudge`
    returns None when the budget cannot pay for it, which leaves the fact unconfirmed.
    """
    status: dict[str, str] = {}
    for fid, answer in first.items():
        if confirmed(answer, draft):
            status[fid] = "ok"
            continue
        again: FactAnswer | None = rejudge(fid)
        if again is None:
            status[fid] = "unconfirmed"
        elif confirmed(again, draft):
            status[fid] = "ok"
        else:
            status[fid] = "miss"
    return status


# --- spend ledger ----------------------------------------------------------------------


@dataclass
class Budget:
    cap_usd: float
    spent_usd: float = 0.0

    def remaining(self) -> float:
        return self.cap_usd - self.spent_usd

    def can_afford(self, amount: float) -> bool:
        return amount <= self.remaining() + 1e-9

    def charge(self, cost: float) -> None:
        self.spent_usd += max(cost, 0.0)


# --- pass rule -------------------------------------------------------------------------


@dataclass
class RunRecord:
    cap_usd: float
    spent_usd: float = 0.0
    structural: list[str] = field(default_factory=list)
    forbid: list[str] = field(default_factory=list)
    misses: list[str] = field(default_factory=list)
    unconfirmed: list[str] = field(default_factory=list)
    incomplete: list[str] = field(default_factory=list)
    cap_stopped: bool = False
    controls: dict[str, bool | None] = field(default_factory=dict)


def verdict(rec: RunRecord) -> tuple[str, list[str]]:
    """pass, fail, or invalid (a control was not caught: the judge cannot be trusted)."""
    not_caught: list[str] = [c for c in CONTROLS if rec.controls.get(c) is False]
    if not_caught:
        return "invalid", [f"control {c} not caught by the judge" for c in not_caught]
    reasons: list[str] = []
    reasons += [f"structural: {m}" for m in rec.structural]
    reasons += [f"forbidden: {m}" for m in rec.forbid]
    if len(rec.misses) + len(rec.unconfirmed) > MAX_CONFIRMED_MISSES:
        reasons += [f"lost or blurred fact: {m}" for m in rec.misses]
        reasons += [f"fact could not be re-judged: {m}" for m in rec.unconfirmed]
    reasons += [f"incomplete draft: {m}" for m in rec.incomplete]
    if rec.cap_stopped:
        reasons.append("stopped by the spend cap before every call ran")
    reasons += [f"control {c} not run" for c in CONTROLS if rec.controls.get(c) is None]
    if rec.spent_usd > rec.cap_usd + 1e-9:
        reasons.append(f"spend {rec.spent_usd:.2f} exceeds cap {rec.cap_usd:.2f}")
    return ("fail", reasons) if reasons else ("pass", [])
