# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Rubric loader and the built-in deterministic checks (stdlib only)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from utils import parse_partitions_dag

RUBRICS_DIR: Path = Path(__file__).resolve().parent.parent / "rubrics"
DOC_TYPES: tuple[str, ...] = (
    "prd", "ux", "technical-brief", "operator-experience", "tech-design", "approach", "tasks",
    "tweaklet", "buglet", "decisions", "consistency-findings", "requirements-intake",
)
RUBRIC_BLOCK: re.Pattern[str] = re.compile(r"```json rubric\s*\n(.*?)```", re.DOTALL)
SEVERITIES: tuple[str, ...] = ("blocking", "advisory")
KINDS: tuple[str, ...] = ("deterministic", "judged")


class RubricError(Exception):
    """A rubric file is missing or malformed."""


@dataclass(frozen=True)
class Criterion:
    id: str
    severity: str
    kind: str
    statement: str
    how_to_verify: str = ""
    check: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    question: str | None = None


@dataclass(frozen=True)
class Failure:
    criterion: str
    severity: str
    message: str
    path: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"rule": self.criterion, "severity": self.severity, "message": self.message, "path": self.path}


def rubric_path(doc_type: str) -> Path:
    return RUBRICS_DIR / f"{doc_type}.md"


def load(doc_type: str, rubrics_dir: Path | None = None) -> list[Criterion]:
    path: Path = (rubrics_dir or RUBRICS_DIR) / f"{doc_type}.md"
    if not path.exists():
        raise RubricError(f"rubric missing: {path}")
    m = RUBRIC_BLOCK.search(path.read_text())
    if not m:
        raise RubricError(f"{path.name}: no ```json rubric block")
    try:
        data: Any = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise RubricError(f"{path.name}: invalid JSON: {e}") from e
    if not isinstance(data, dict) or data.get("type") != doc_type or not isinstance(data.get("criteria"), list) or not data["criteria"]:
        raise RubricError(f"{path.name}: needs type == {doc_type!r} and a non-empty criteria list")
    out: list[Criterion] = []
    seen: set[str] = set()
    for raw in data["criteria"]:
        if not isinstance(raw, dict):
            raise RubricError(f"{path.name}: criterion must be an object")
        cid: str = str(raw.get("id", ""))
        if not cid.startswith(doc_type + ".") or cid in seen:
            raise RubricError(f"{path.name}: bad or duplicate criterion id {cid!r}")
        seen.add(cid)
        if raw.get("severity") not in SEVERITIES or raw.get("kind") not in KINDS or not raw.get("statement"):
            raise RubricError(f"{path.name}: {cid} needs severity, kind and statement")
        check: str | None = raw.get("check")
        if raw["kind"] == "deterministic" and check not in CHECKS:
            raise RubricError(f"{path.name}: {cid} names unknown check {check!r}")
        if raw["kind"] == "judged" and not raw.get("how_to_verify"):
            raise RubricError(f"{path.name}: judged criterion {cid} needs how_to_verify")
        out.append(Criterion(cid, raw["severity"], raw["kind"], raw["statement"], raw.get("how_to_verify", ""),
                             check, raw.get("args") or {}, raw.get("question")))
    return out


# --- document helpers -----------------------------------------------------------------

def strip_fences(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def front_matter(text: str) -> str | None:
    m = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    return m.group(1) if m else None


def section(text: str, heading: str, level: int = 2) -> str | None:
    """Body under `## heading` up to the next heading of the same or higher level."""
    pat = re.compile(rf"^{'#' * level} {re.escape(heading)}\s*$", re.MULTILINE)
    m = pat.search(text)
    if not m:
        return None
    rest: str = text[m.end():]
    nxt = re.search(rf"^#{{1,{level}}} ", rest, re.MULTILINE)
    return rest[: nxt.start()] if nxt else rest


def parse_partitions(approach_text: str, approach_path: Path | None = None) -> list[dict[str, Any]]:
    """Partitions from the `yaml partitions` block, else from `### Partition N: title → `feat/x`` headings."""
    if approach_path is not None:
        dag = parse_partitions_dag(approach_path)
        if dag:
            return [{"name": d["name"], "branch": d["name"], "modules": list(d.get("modules") or [])} for d in dag]
    out: list[dict[str, Any]] = []
    heading = re.compile(r"^### Partition \d+: (.+?)(?: → `(feat/[^`]+)`)?\s*$", re.MULTILINE)
    matches = list(heading.finditer(approach_text))
    for i, m in enumerate(matches):
        end: int = matches[i + 1].start() if i + 1 < len(matches) else len(approach_text)
        body: str = approach_text[m.end():end]
        mod = re.search(r"\*\*Modules\*\*:\s*(.*?)(?:\n\s*\n|\n\*\*|\Z)", body, re.DOTALL)
        modules: list[str] = re.findall(r"`([^`]+)`", mod.group(1)) if mod else []
        out.append({"name": m.group(1).strip(), "branch": m.group(2) or "", "modules": modules})
    return out


# --- deterministic checks -------------------------------------------------------------
# Each check: (doc_path, text, folder, args) -> list of message strings (empty = pass).

def _front_matter_keys(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    fm: str | None = front_matter(text)
    if fm is None:
        return ["missing front matter block"]
    return [f"front matter missing key `{k}`" for k in args.get("keys", []) if not re.search(rf"^{re.escape(k)}:", fm, re.MULTILINE)]


def _progress_complete(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    body: str | None = section(text, "Progress")
    if body is None:
        return ["missing `## Progress` section"]
    unchecked: list[str] = re.findall(r"^- \[ \] (.+)$", body, re.MULTILINE)
    return [f"Progress item not complete: {u}" for u in unchecked]


def _sections_nonempty(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for h in args.get("sections", []):
        body: str | None = section(text, h, args.get("level", 2))
        if body is None:
            out.append(f"missing section `{h}`")
        elif not re.sub(r"[-\s|]", "", strip_fences(body)) and "```" not in body:
            out.append(f"section `{h}` is empty")
    return out


PLACEHOLDER: re.Pattern[str] = re.compile(r"(?<!\{)\{[A-Z][^{}\n]*\s[^{}\n]*\}(?!\})|\b(?:TODO|TBD|FIXME|XXX)\b")


def _no_placeholders(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    body: str = strip_fences(text)
    return [f"placeholder left in document: {m.group(0)[:60]}" for m in PLACEHOLDER.finditer(body)][:5]


def _table_has_rows(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    heading: str = args["heading"]
    body: str | None = section(text, heading, args.get("level", 2))
    if body is None:
        return [f"missing section `{heading}`"]
    rows = [ln for ln in body.splitlines() if ln.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", ln)]
    return [] if len(rows) >= 2 else [f"section `{heading}` has no table data rows"]


# A requirement id is `FR-` (or `FR` before a digit) plus dotted or hyphenated parts: FR-1, FR-1.1, FR-auth-login.
FR_ID: str = r"FR(?:-|(?=\d))\w+(?:[.-]\w+)*"
FR_HEADING: str = r"^#{3,4} (" + FR_ID + r")\b.*$"
# Atomic group: without it a long `**FR-` line with no colon backtracks quadratically.
FR_BOLD_LINE: str = r"^\*\*((?>" + FR_ID + r"))[^*\n]*(?::\*\*|\*\*:)"  # colon inside or after the bold
FENCED_BLOCK: re.Pattern[str] = re.compile(r"^(`{3,}|~{3,}).*?^\1", re.DOTALL | re.MULTILINE)  # closes on the same fence at a line start


def _without_comments(text: str) -> str:
    """Remove `<!-- ... -->`. An opener with no `-->` after it is kept, and so is every later one: no closer can follow either.
    Each search starts where the last one ended, so the scan stays linear."""
    out: list[str] = []
    pos: int = 0
    while (start := text.find("<!--", pos)) >= 0 and (end := text.find("-->", start + 4)) >= 0:
        out.append(text[pos:start])
        pos = end + 3
    out.append(text[pos:])
    return "".join(out)


def _without_code_and_comments(text: str) -> str:
    return _without_comments(FENCED_BLOCK.sub("", text))


def _requirement_ids(text: str) -> set[str]:
    """IDs from `### FR-n` headings (technical brief) and `**FR-X.Y:**` or `**FR-X.Y (Title):**` lines (PRD template).
    IDs inside fenced code blocks and comments are not requirements."""
    body: str = _without_code_and_comments(text)
    return {m.group(1) for m in re.finditer(FR_HEADING, body, re.MULTILINE)} | {m.group(1) for m in re.finditer(FR_BOLD_LINE, body, re.MULTILINE)}


def _fr_sections(text: str) -> list[tuple[str, str]]:
    heads = list(re.finditer(FR_HEADING, text, re.MULTILINE))
    out: list[tuple[str, str]] = []
    for i, m in enumerate(heads):
        end: int = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.append((m.group(1), text[m.end():end]))
    return out


def _every_fr_has_acceptance(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    frs = _fr_sections(text)
    if not frs:
        return ["no `### FR-n` requirement headings found"]
    return [f"{fid} has no acceptance criteria" for fid, body in frs if "acceptance" not in body.lower()]


def _partitions_have_modules(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    parts = parse_partitions(text, path)
    if not parts:
        return ["no partitions found in approach.md"]
    return [f"partition `{p['name']}` declares no modules" for p in parts if not p["modules"]]


def _tasks_map_to_partitions(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    approach: Path = folder / "approach.md"
    if not approach.exists():
        return ["approach.md missing; cannot map tasks to partitions"]
    branches: set[str] = {p["branch"] for p in parse_partitions(approach.read_text(), approach) if p["branch"]}
    task_secs: set[str] = set(re.findall(r"^## Partition: (\S+)", text, re.MULTILINE))
    out: list[str] = [f"tasks section `{s}` matches no partition" for s in sorted(task_secs - branches)]
    out += [f"partition `{b}` has no tasks section" for b in sorted(branches - task_secs)]
    ids: list[str] = re.findall(r"<!-- id: ([^ ]+) -->", text)
    out += [f"duplicate task id {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return out


def _tasks_cover_requirements(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    ids: set[str] = set()
    for name in ("technical-brief.md", "prd.md"):
        p: Path = folder / name
        if p.exists():
            ids |= _requirement_ids(p.read_text())
    # Whole tokens, so FR-1 is not cited by FR-1.1, FR-1.10 or FR-1-retry.
    cited: set[str] = set(re.findall(r"(?<![\w.-])" + FR_ID, _without_code_and_comments(text)))
    return [f"requirement {i} is not referenced by any task" for i in sorted(ids) if i not in cited]


def _links_resolve(path: Path, text: str, folder: Path, args: dict[str, Any]) -> list[str]:
    from utils import get_project_root

    out: list[str] = []
    for target in re.findall(r"\]\(([^)\s]+)\)", strip_fences(text)):
        if re.match(r"^(https?:|mailto:|#)", target):
            continue
        rel: str = target.split("#")[0]
        if rel and not ((folder / rel).exists() or (get_project_root() / rel).exists()):
            out.append(f"link does not resolve: {target}")
    return out


CHECKS: dict[str, Callable[[Path, str, Path, dict[str, Any]], list[str]]] = {
    "front_matter_keys": _front_matter_keys,
    "progress_complete": _progress_complete,
    "sections_nonempty": _sections_nonempty,
    "no_placeholders": _no_placeholders,
    "table_has_rows": _table_has_rows,
    "every_fr_has_acceptance": _every_fr_has_acceptance,
    "partitions_have_modules": _partitions_have_modules,
    "tasks_map_to_partitions": _tasks_map_to_partitions,
    "tasks_cover_requirements": _tasks_cover_requirements,
    "links_resolve": _links_resolve,
}


def doc_type_of(filename: str) -> str:
    return filename[:-3] if filename.endswith(".md") else filename


def run_deterministic(doc: Path, doc_type: str, folder: Path | None = None, rubrics_dir: Path | None = None) -> list[Failure]:
    """Run every deterministic criterion for the document; returns failures (blocking and advisory)."""
    folder = folder or doc.parent
    if not doc.exists():
        return [Failure(f"{doc_type}.exists", "blocking", f"{doc.name} was not written", str(doc))]
    text: str = doc.read_text()
    failures: list[Failure] = []
    for c in load(doc_type, rubrics_dir):
        if c.kind != "deterministic" or c.check is None:
            continue
        for msg in CHECKS[c.check](doc, text, folder, c.args):
            failures.append(Failure(c.id, c.severity, msg, str(doc)))
    return failures
