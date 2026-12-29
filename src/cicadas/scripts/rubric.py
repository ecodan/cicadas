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
FR_HEADING: str = r"^[ \t>]*#{3,4}[ \t]+(" + FR_ID + r")\b.*$"  # any indent or blockquote: a list item can hold a heading
# Atomic group: without it a long `**FR-` line with no colon backtracks quadratically.
FR_BOLD_LINE: str = r"^[ \t>]*\*\*((?>" + FR_ID + r"))[^*\n]*:\*\*"
# A fence may sit inside blockquotes; four or more spaces of indent make an indented code block instead.
FENCE_OPEN: re.Pattern[str] = re.compile(r"(?:[ ]{0,3}>[ ]?)*[ ]{0,3}(`{3,}|~{3,})")
FENCE_CLOSE: re.Pattern[str] = re.compile(r"(?:[ ]{0,3}>[ ]?)*[ ]{0,3}(`{3,}|~{3,})[ \t]*")


def _normalise_newlines(text: str) -> str:
    """CommonMark counts CR and CRLF as line endings too."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _strip_hidden(text: str) -> str:
    """Remove fenced code blocks and HTML comments in document order, so a fence inside a comment cannot hide prose and a
    comment inside a fence cannot hide a fence. A fence opens at 0-3 spaces of indent (inside an optional blockquote `>`),
    a backtick info string cannot hold backticks, and a closer has the opener's character, is at least as long, and
    has nothing else. A fence with no closer, and a comment with no `-->` after it, are kept so a malformed file cannot hide
    requirements."""
    lines: list[str] = [ln for ln in re.split(r"(?<=\n)", text) if ln]  # split on \n only, after normalising newlines
    n: int = len(lines)
    no_more_comments: bool = False  # set once a `<!--` has no `-->` after it, so no later one closes either
    # closer_best[c][j]: the longest closing run of character c on any line from j onwards (0 if none).
    closer_best: dict[str, list[int]] = {"`": [0] * (n + 1), "~": [0] * (n + 1)}
    closer_at: list[tuple[str, int] | None] = []
    for ln in lines:
        m = FENCE_CLOSE.fullmatch(ln.rstrip("\n"))
        closer_at.append((m.group(1)[0], len(m.group(1))) if m else None)
    for j in range(n - 1, -1, -1):
        for c in closer_best:
            closer_best[c][j] = closer_best[c][j + 1]
        if closer_at[j] is not None:
            c, length = closer_at[j]
            closer_best[c][j] = max(closer_best[c][j], length)
    out: list[str] = []
    in_comment: bool = False
    offset: int = 0  # absolute offset of the current line in text
    i: int = 0
    while i < n:
        line: str = lines[i]
        if not in_comment:
            m = FENCE_OPEN.match(line)
            if m and not (m.group(1)[0] == "`" and "`" in line[m.end():]):
                char, length = m.group(1)[0], len(m.group(1))
                if closer_best[char][i + 1] >= length:  # a closer exists: drop the block through the first one
                    close: int = next(j for j in range(i + 1, n) if (closer_at[j] or ("", 0))[0] == char and (closer_at[j] or ("", 0))[1] >= length)
                    offset += sum(len(x) for x in lines[i : close + 1])
                    i = close + 1
                    continue
        kept: list[str] = []
        p: int = 0  # index into `line`; only moves forward, so the scan is linear
        while p < len(line):
            if in_comment:
                e: int = line.find("-->", p)
                if e < 0:
                    break
                p, in_comment = e + 3, False
                continue
            st: int = line.find("<!--", p)
            ticks: int = 0  # backticks between p and the candidate; an odd count means the candidate is inside a code span
            cursor: int = p
            while st >= 0:
                ticks += line.count("`", cursor, st)
                cursor = st
                if ticks % 2 == 0:
                    break
                st = line.find("<!--", st + 4)
            if st >= 0 and (line.startswith("<!-->", st) or line.startswith("<!--->", st)):  # CommonMark: an empty comment closes at once
                kept.append(line[p:st])
                p = st + (5 if line.startswith("<!-->", st) else 6)
                continue
            if st >= 0 and not no_more_comments and text.find("-->", offset + st + 4) < 0:
                no_more_comments = True  # no closer after this opener, so none after any later opener either
            if st < 0 or no_more_comments:  # no comment, or an unclosed one: keep the text
                kept.append(line[p:])
                break
            kept.append(line[p:st])
            p, in_comment = st + 4, True
        out.append("".join(kept))
        offset += len(line)
        i += 1
    return "".join(out)


def _requirement_ids(text: str) -> set[str]:
    """IDs from `### FR-n` headings (technical brief) and `**FR-X.Y:**` or `**FR-X.Y (Title):**` lines (PRD template).
    IDs inside fenced code blocks are examples, not requirements."""
    body: str = _strip_hidden(_normalise_newlines(text))
    ids: set[str] = {m.group(1) for m in re.finditer(FR_HEADING, body, re.MULTILINE)}
    ids |= {m.group(1) for m in re.finditer(FR_BOLD_LINE, body, re.MULTILINE)}
    return ids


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
    body: str = _strip_hidden(_normalise_newlines(text))
    cited: set[str] = set()  # whole tokens, so FR-1 is not cited by FR-1.1 or FR-1-retry; a range such as FR-1.1-FR-1.3 cites both ends
    for token in re.findall(r"(?<![\w.-])" + FR_ID, body):
        cited.update(re.split(r"-(?=FR)", token))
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
