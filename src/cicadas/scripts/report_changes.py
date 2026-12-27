# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
What changed from the original request: joins the amendments in the specs, the
saved final check and the comparison with the saved originals.

No source is trusted alone. An amendment the reviewer left out is still listed,
and a difference the builder never recorded comes from the reviewer.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from amendments import AMENDABLE, SELF_APPROVED, Amendment, Document, problems, read, sentence

DESIGN_DOC: str = "tech-design.md"
DOC_NAMES: dict[str, str] = {
    "prd.md": "PRD",
    "ux.md": "experience",
    "technical-brief.md": "technical brief",
    "operator-experience.md": "operator experience",
    DESIGN_DOC: "tech design",
}
LOOSER: frozenset[str] = frozenset(("loosens", "removes"))
NOT_REVIEWED: str = "not reviewed"
NOT_SAVED: str = "Original not saved, so changes to the specs could not be checked."
UNRECORDED: str = "Found in review"
TEXT_LIMIT: int = 400


@dataclass(frozen=True)
class Row:
    title: str
    original: str
    built: str
    why: str
    source: str
    view: str
    doc: str = ""  # document and anchor to link to; empty when nobody recorded the difference
    anchor: str = ""
    approved: str = ""
    note: str = ""
    effect: str = ""
    looser: bool = False  # this amendment or one it replaced
    loosens: bool = False  # this amendment itself, by its own effect or the reviewer's
    earlier: tuple[tuple[str, bool], ...] = ()  # amendments this one replaced, each with whether it is a warning

    @property
    def self_approved(self) -> bool:
        return self.approved.startswith(SELF_APPROVED)

    @property
    def recorded(self) -> bool:
        return bool(self.doc)

    @property
    def source_notes(self) -> list[tuple[str, bool]]:
        """What to say under the source, each with whether it is a warning."""
        if not self.recorded:
            return [("Not recorded by the builder", True)]
        return [(f"{self.effect.capitalize()} the original", self.loosens), (f"Approved by: {self.approved}", self.self_approved), *self.earlier]

    @property
    def doubtful(self) -> bool:
        return self.view != "reasonable"


@dataclass
class Changes:
    headline: str = "Not checked"
    as_requested: bool = False
    counted: bool = False  # a per-requirement list exists
    stale: bool = False
    independence: str = ""
    independent: bool = False
    models: str = ""
    unmet: list[str] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)
    design: list[Row] = field(default_factory=list)
    silent_edits: list[str] = field(default_factory=list)
    remarks: list[str] = field(default_factory=list)


def _dicts(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def final_check(records: list[dict]) -> dict | None:
    """The requirements record that counts: the newest with a list, which a later skip or bare count cannot replace."""
    found: list[dict] = [r for r in records if r.get("kind") == "requirements" and r.get("type") in ("review", "skip")]
    listed: list[dict] = [r for r in found if r["type"] == "review" and _dicts(r.get("requirements"))]
    return (listed or found or [None])[-1]


def unmet(record: dict | None) -> list[str]:
    return [f"{r.get('id')}: {r.get('evidence', '')}" for r in _dicts((record or {}).get("requirements")) if r.get("result") == "not met"]


def independence(record: dict) -> tuple[str, bool]:
    """(sentence, whether someone other than the builder checked)."""
    if record.get("by") != "separate":
        return "Checked by the same agent that built it", False
    builder: str = str(record.get("builder_model") or "").strip()
    if not builder:
        return "Checked by a separate agent with a fresh context", True
    if builder.lower() == str(record.get("model") or "").strip().lower():
        return "Checked by a separate agent with a fresh context, using the same model", True
    return "Checked by a different model with a fresh context", True


def _short(text: str) -> str:
    text = re.sub(r"\A#{1,6} +", "", text.strip())
    return text if len(text) <= TEXT_LIMIT else text[:TEXT_LIMIT].rstrip() + "…"


def _count_line(record: dict) -> str:
    results: list[object] = [r.get("result") for r in _dicts(record.get("requirements"))]
    parts: list[str] = [f"{results.count('met')} met as written"]
    parts += [f"{results.count(result)} {words}" for result, words in (("amended", "met as amended"), ("not met", "not met")) if result in results]
    return f"{len(results)} requirement{'' if len(results) == 1 else 's'}: {', '.join(parts)}"


def _amendment_row(name: str, entry: Amendment, doc: Document, judged: dict[str, dict]) -> Row:
    chain: list[int] = [entry.number]
    by_number: dict[int, Amendment] = {a.number: a for a in doc.amendments}
    while (earlier := by_number.get(chain[-1])) and earlier.replaces in by_number and earlier.replaces not in chain:
        chain.append(earlier.replaces)
    judgment: dict = judged.get(f"{name} A{entry.number}", {})
    note: str = str(judgment.get("note") or "")
    effect: object = judgment.get("effect")
    if effect and effect != entry.effect:
        note = f"The reviewer says it {effect} the original; it was recorded as {entry.effect}. {note}".strip()
    earlier: list[tuple[str, bool]] = []
    loosens: bool = entry.effect in LOOSER or effect in LOOSER
    looser: bool = loosens
    for number in chain[1:]:
        old: Amendment = by_number[number]
        said: dict = judged.get(f"{name} A{number}", {})
        view: str = str(said.get("view") or NOT_REVIEWED)
        loose: bool = old.effect in LOOSER or said.get("effect") in LOOSER
        looser = looser or loose
        alone: bool = old.fields.get("Approved by", "").startswith(SELF_APPROVED)
        disputed: str = f", the reviewer says {said['effect']}" if said.get("effect") and said["effect"] != old.effect else ""
        earlier.append((
            f"Before that, A{number}: {old.effect}{disputed}; approved by {old.fields.get('Approved by', '')}; reviewer: {view}",
            loose or alone or view not in ("reasonable", NOT_REVIEWED),
        ))
    source: str = f"{DOC_NAMES[name]} A{entry.number}"
    if len(chain) > 1:
        source += f" (replaces {', '.join(f'A{n}' for n in chain[1:])})"
    return Row(
        title=entry.fields.get("Changes", ""),
        original=_short(doc.originals.get(entry.number, "")) or "Not in the original",
        built=_short(entry.fields.get("Now", "")),
        why=_short(entry.fields.get("Why", "")) or "Not explained",
        source=source,
        view=str(judgment.get("view") or NOT_REVIEWED),
        doc=name,
        anchor=f"a{entry.number}",
        approved=entry.fields.get("Approved by", ""),
        note=note,
        effect=entry.effect,
        looser=looser,
        loosens=loosens,
        earlier=tuple(earlier),
    )


def _order(row: Row) -> int:
    return 0 if not row.recorded else 1 if row.looser else 2


def collect(folder: Path, root: Path, records: list[dict], stale: bool = False) -> Changes:
    """`stale` says the code changed after the final check."""
    changes = Changes(stale=stale)
    failures, remarks = problems(folder, root)
    changes.silent_edits = [str(problem) for problem in failures]
    saved: bool = not any(remark.startswith("original not saved") for remark in remarks)
    changes.remarks = [NOT_SAVED] if not saved else [sentence(remark) for remark in remarks]

    record: dict | None = final_check(records)
    judged: dict[str, dict] = {" ".join(str(j.get("amendment", "")).split()): j for j in _dicts((record or {}).get("amendments"))}
    known: set[str] = set()
    for name in AMENDABLE:
        path: Path = folder / name
        if not path.is_file():
            continue
        doc: Document = read(path.read_text(encoding="utf-8", errors="replace"))
        replaced: set[int | None] = {entry.replaces for entry in doc.amendments}
        known |= {f"{name} A{entry.number}" for entry in doc.amendments}
        rows: list[Row] = [_amendment_row(name, entry, doc, judged) for entry in doc.amendments if entry.number not in replaced]
        (changes.design if name == DESIGN_DOC else changes.rows).extend(rows)
    for item in _dicts((record or {}).get("differences")):
        row = Row(
            title="",
            original=_short(str(item.get("original", ""))) or "Not in the original",
            built=_short(str(item.get("built", ""))),
            why=_short(str(item.get("why") or "")) or "Not explained",
            source=UNRECORDED,
            view=str(item.get("view") or NOT_REVIEWED),
        )
        (changes.design if item.get("scope") == "design" else changes.rows).append(row)
    changes.rows.sort(key=_order)
    changes.design.sort(key=_order)
    lost: list[str] = sorted(set(judged) - known)
    changes.remarks += [f"The final check names an amendment that does not exist: {name}." for name in lost]

    if record is None:
        return changes
    if record.get("type") == "skip":
        changes.headline = f"Not checked: {record.get('reason', '')}"
        return changes
    changes.independence, changes.independent = independence(record)
    changes.models = "Models, as reported by the agent: " + (
        f"builder {record['builder_model']}, reviewer {record.get('model')}." if record.get("builder_model") else f"reviewer {record.get('model')}."
    )
    changes.counted = bool(_dicts(record.get("requirements")))
    changes.unmet = unmet(record)
    if not changes.counted:
        count: str = f"{record.get('met')} of {record.get('of')} requirements met. " if "of" in record else ""
        changes.headline = f"{count}No list of differences was saved"
    else:
        all_met: bool = all(r.get("result") == "met" for r in _dicts(record.get("requirements")))
        clean: bool = not (changes.rows or changes.design or changes.silent_edits or lost)
        changes.as_requested = all_met and clean and saved and not stale
        changes.headline = "Built as requested" if changes.as_requested else _count_line(record)
    if stale:
        changes.headline = f"Out of date: the code changed after this check. It said: {changes.headline}"
    return changes


# ── Markdown for the Builder's review ───────────────────────────────────────────


def _cell(text: str) -> str:
    """Text from a file as one table cell: no line breaks, column marks, HTML or mentions."""
    text = " ".join(re.sub(r"^\s*(?:```|~~~).*$", "", text, flags=re.MULTILINE).split())
    text = text.replace("\\", "\\\\").replace("|", "\\|").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"@(?=\w)", "@\u200b", text)


def _table(rows: list[Row]) -> list[str]:
    out: list[str] = ["| Original | Built | Why | Source | Reviewer's view |", "|---|---|---|---|---|"]
    for row in rows:
        source: str = _cell(row.source) + "".join(f"<br>{'⚠ ' if warn else ''}{_cell(text)}" for text, warn in row.source_notes)
        view: str = ("⚠ " if row.doubtful else "") + _cell(row.view) + (f"<br>{_cell(row.note)}" if row.note else "")
        out.append(f"| {_cell(row.original)} | {_cell(row.built)} | {_cell(row.why)} | {source} | {view} |")
    return out


def as_markdown(changes: Changes) -> str:
    out: list[str] = ["## What changed from the original request", "", f"**{_cell(changes.headline)}**"]
    if changes.independence:
        out += ["", f"{'' if changes.independent else '⚠ '}{changes.independence}. {_cell(changes.models)}"]
    if changes.silent_edits:
        out += ["", "⚠ **The original wording was changed without an amendment:**", "", *(f"- {_cell(item)}" for item in changes.silent_edits)]
    if changes.unmet:
        out += ["", "**Not met:**", "", *(f"- {_cell(item)}" for item in changes.unmet)]
    if changes.rows:
        out += ["", *_table(changes.rows)]
    if changes.design:
        out += ["", "### Design decisions that changed", "", *_table(changes.design)]
    if changes.remarks:
        out += ["", *(f"- {_cell(item)}" for item in changes.remarks)]
    return "\n".join(out) + "\n"
