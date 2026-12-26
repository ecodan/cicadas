# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Saved originals and spec amendments: the format, how one is added, and how a
silent edit is found.

After kickoff the wording of an amendable document stays. A change is tagged
and described in the document's Amendments section. `problems` compares each
document with the copy kickoff saved, and that copy with git history.
"""

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

ORIGINALS: str = "original"
FROZEN: tuple[str, ...] = ("requirements.md",)
AMENDABLE: tuple[str, ...] = ("prd.md", "ux.md", "technical-brief.md", "operator-experience.md", "tech-design.md")
LIGHTWEIGHT: tuple[str, ...] = ("tweaklet.md", "buglet.md")
EFFECTS: tuple[str, ...] = ("loosens", "tightens", "replaces", "adds", "removes")
LABELS: tuple[str, ...] = ("Changes", "Date and stage", "Now", "Why", "By", "Approved by", "Effect", "Replaces")
SELF_APPROVED: str = "same agent that built it"

START: str = "<!-- amendments:start -->"
END: str = "<!-- amendments:end -->"
HEADING: str = "## Amendments"
_NUMBERS: str = r"(A[1-9]\d*(?:, A[1-9]\d*)*)"
_OPEN_RE: re.Pattern[str] = re.compile(rf"<!-- amended: {_NUMBERS} -->")
_CLOSE_RE: re.Pattern[str] = re.compile(rf"<!-- /amended: {_NUMBERS} -->")
_MARKER_RE: re.Pattern[str] = re.compile(r"<!--\s*/?amend(?:ed|ments):")
_FENCE_RE: re.Pattern[str] = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
_ITEM_FENCE_RE: re.Pattern[str] = re.compile(r"(\s*(?:(?:[-*+]|\d{1,9}[.)])\s+)+)(`{3,}|~{3,})(.*)")  # opened on the line of a list item
_CLOSING_RE: re.Pattern[str] = re.compile(r"( *)(`{3,}|~{3,})")
_ANCHOR_RE: re.Pattern[str] = re.compile(r'<a id="a(\d+)"></a>')
_LABEL_RE: re.Pattern[str] = re.compile(rf"- ({'|'.join(LABELS)}): ?(.*)")
_STAMP_RE: re.Pattern[str] = re.compile(r"^\d{8}-?\d{6}-")
_DELIMITER_RE: re.Pattern[str] = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*")
_LIST_RE: re.Pattern[str] = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")


class AmendError(Exception):
    """The amendment cannot be written; the message says what to do."""


@dataclass(frozen=True)
class Problem:
    doc: str
    message: str
    line: int | None = None

    def __str__(self) -> str:
        return f"{self.doc}{f' line {self.line}' if self.line else ''}: {self.message}"


@dataclass(frozen=True)
class Amendment:
    number: int
    fields: dict[str, str]

    @property
    def effect(self) -> str:
        return self.fields.get("Effect", "")

    @property
    def replaces(self) -> int | None:
        found: re.Match[str] | None = re.fullmatch(r"A(\d+)", self.fields.get("Replaces", ""))
        return int(found.group(1)) if found else None

    @property
    def identity(self) -> tuple[str, ...]:
        """What must never change once committed. A merge may renumber entries."""
        return tuple(self.fields.get(label, "") for label in LABELS if label != "Replaces")


@dataclass(frozen=True)
class Change:
    """One amendment to add. Exactly one of text, section, replaces and new says where."""

    now: str
    why: str
    by: str
    approved_by: str
    effect: str
    stage: str
    title: str = ""
    text: str | None = None
    section: str | None = None
    replaces: int | None = None
    new: bool = False


@dataclass
class _Line:
    number: int
    text: str
    kind: str = "text"  # text, front, open, close, link or section
    fence: int | None = None  # number of the line that opened the code fence
    inside: tuple[int, ...] = ()  # amendments whose tags enclose this line


@dataclass
class Document:
    lines: list[_Line]
    amendments: list[Amendment] = field(default_factory=list)
    tags: list[tuple[int, ...]] = field(default_factory=list)
    originals: dict[int, str] = field(default_factory=dict)  # amendment number → the wording it changes
    errors: list[tuple[int, str]] = field(default_factory=list)


def _numbers(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"A(\d+)", text))


def _names(numbers: tuple[int, ...]) -> str:
    return ", ".join(f"A{n}" for n in numbers)


def _link(numbers: tuple[int, ...]) -> str:
    return "> Amended: see " + ", ".join(f"[A{n}](#a{n})" for n in numbers)


# ── Reading ──────────────────────────────────────────────────────────────────


def _parse_entries(lines: list[_Line], doc: Document) -> None:
    """Read the Amendments section. Anything that is not part of an entry is an error."""
    number: int | None = None
    fields: dict[str, list[str]] = {}
    expecting: str = "heading"
    start: int = lines[0].number if lines else 0

    def finish() -> None:
        if number is None:
            return
        if tuple(fields) != LABELS:
            missing: list[str] = [label for label in LABELS if label not in fields]
            detail: str = f"no {', '.join(missing)}" if missing else "its lines are out of order"
            doc.errors.append((start, f"entry A{number} is incomplete: {detail}"))
        doc.amendments.append(Amendment(number, {k: "\n".join(v).strip("\n") for k, v in fields.items()}))

    for line in lines:
        text: str = line.text.rstrip()
        anchor: re.Match[str] | None = _ANCHOR_RE.fullmatch(text)
        label: re.Match[str] | None = _LABEL_RE.fullmatch(text)
        if expecting == "heading" and text == HEADING:
            expecting = "anchor"
        elif not text:
            if fields:
                fields[list(fields)[-1]].append("")
        elif anchor and expecting != "title":
            finish()
            number, fields, start, expecting = int(anchor.group(1)), {}, line.number, "title"
        elif expecting == "title" and text == f"### A{number}":
            expecting = "labels"
        elif expecting == "labels" and label and label.group(1) not in fields:
            fields[label.group(1)] = [label.group(2)]
        elif expecting == "labels" and fields and line.text.startswith("  "):
            fields[list(fields)[-1]].append(line.text[2:].rstrip())
        else:
            doc.errors.append((line.number, "text in the Amendments section that is not part of an entry"))
    finish()


def read(text: str) -> Document:
    """Classify every line. Marks count only at column 0 and outside a code fence."""
    doc = Document([_Line(i, raw) for i, raw in enumerate(text.splitlines(), 1)])
    lines: list[_Line] = doc.lines
    index: int = 0
    if lines and lines[0].text.rstrip() == "---":
        close: int | None = next((i for i, line in enumerate(lines[1:], 1) if line.text.rstrip() == "---"), None)
        if close is not None:
            for line in lines[: close + 1]:
                line.kind = "front"
            index = close + 1

    fence: tuple[int, str, int] | None = None  # first line, its marks, and how far its list item indents
    opened: tuple[_Line, tuple[int, ...]] | None = None
    while index < len(lines):
        line = lines[index]
        text_: str = line.text.rstrip()
        if fence and text_ and len(text_) - len(text_.lstrip()) < fence[2]:
            fence = None  # the list item ended, and its fence with it
        mark: re.Match[str] | None = _FENCE_RE.fullmatch(text_)
        item: re.Match[str] | None = _ITEM_FENCE_RE.fullmatch(text_)
        marks, info = (mark.group(1), mark.group(2)) if mark else (item.group(2), item.group(3)) if item else ("", "")
        if fence:
            line.fence = fence[0]
            closing: re.Match[str] | None = _CLOSING_RE.fullmatch(text_)
            if closing and closing.group(2).startswith(fence[1]) and len(closing.group(1)) <= fence[2] + 3:
                fence = None
        elif marks and not (marks[0] == "`" and "`" in info):
            fence = (line.number, marks, len(item.group(1)) if item else 0)
            line.fence = line.number
        elif text_ == START:
            end: int | None = next((i for i in range(index + 1, len(lines)) if lines[i].text.rstrip() == END), None)
            if end is None:
                doc.errors.append((line.number, "the Amendments section is not closed"))
                index += 1
                continue
            for part in lines[index : end + 1]:
                part.kind = "section"
            if opened:
                doc.errors.append((line.number, "the Amendments section is inside an amended block"))
            if any(rest.text.strip() for rest in lines[end + 1 :]):
                doc.errors.append((end + 2, "the Amendments section must be the last thing in the document"))
            _parse_entries(lines[index + 1 : end], doc)
            index = end
        elif found := _OPEN_RE.fullmatch(text_):
            if opened:
                doc.errors.append((line.number, "an amended block starts inside another"))
            line.kind = "open"
            opened = (line, _numbers(found.group(1)))
            doc.tags.append(opened[1])
        elif (found := _CLOSE_RE.fullmatch(text_)) and opened and _numbers(found.group(1)) == opened[1]:
            line.kind = "close"
            for number in opened[1]:
                doc.originals[number] = "\n".join(part.text for part in lines[opened[0].number : index])
            if index + 1 < len(lines) and lines[index + 1].text.rstrip() == _link(opened[1]):
                lines[index + 1].kind = "link"
                index += 1
            opened = None
        if opened and line.kind == "text":
            line.inside = opened[1]
        index += 1
    if opened:
        doc.errors.append((opened[0].number, "an amended block is not closed"))
    return doc


def parse(text: str) -> list[Amendment]:
    return read(text).amendments


def _root_effect(number: int, by_number: dict[int, Amendment]) -> str:
    """The effect of the first amendment in a chain of replacements."""
    seen: set[int] = set()
    while number in by_number and number not in seen:
        seen.add(number)
        earlier: int | None = by_number[number].replaces
        if earlier is None:
            return by_number[number].effect
        number = earlier
    return ""


def structure_problems(doc: Document) -> list[tuple[int | None, str]]:
    """What is wrong with the tags and entries themselves."""
    found: list[tuple[int | None, str]] = list(doc.errors)
    numbers: list[int] = [a.number for a in doc.amendments]
    found += [(None, f"A{n} is used by more than one entry") for n in sorted({n for n in numbers if numbers.count(n) > 1})]
    tagged: list[int] = [n for group in doc.tags for n in group]
    found += [(None, f"A{n} tags more than one block") for n in sorted({n for n in tagged if tagged.count(n) > 1})]
    found += [(None, f"a block is tagged A{n}, but there is no entry A{n}") for n in sorted(set(tagged) - set(numbers))]
    by_number: dict[int, Amendment] = {a.number: a for a in doc.amendments}
    for entry in doc.amendments:
        if entry.fields.get("Effect") not in EFFECTS:
            found.append((None, f"entry A{entry.number} has no valid effect"))
        if "Replaces" in entry.fields and entry.fields["Replaces"] != "none" and entry.replaces is None:
            found.append((None, f"entry A{entry.number} must say `Replaces: none` or name one amendment"))
        if entry.replaces is not None and entry.replaces not in by_number:
            found.append((None, f"A{entry.number} replaces A{entry.replaces}, which has no entry"))
        elif entry.number not in tagged and _root_effect(entry.number, by_number) != "adds":
            found.append((None, f"the tags for A{entry.number} are missing"))
    return found


def _wording(doc: Document) -> list[str]:
    """The approved text, without marks, front matter, blank lines and trailing spaces."""
    return [line.text.rstrip() for line in doc.lines if line.kind == "text" and line.text.strip()]


# ── Writing ──────────────────────────────────────────────────────────────────


def _value(label: str, value: str) -> str:
    first, *rest = value.strip("\n").rstrip().split("\n") if "\n" in value.strip() else [" ".join(value.split())]
    if not rest:
        return f"- {label}: {first}"
    return "\n".join([f"- {label}:", *(f"  {line}".rstrip() for line in (first, *rest))])


def _find(doc: Document, change: Change) -> tuple[int, int]:
    """(first, last) index of the lines the change is about."""
    lines: list[_Line] = doc.lines
    if change.section is not None:
        wanted_heading: str = change.section.strip().lstrip("#").strip()
        heads: list[tuple[int, int]] = [
            (i, len(m.group(1)))
            for i, line in enumerate(lines)
            if line.kind == "text" and line.fence is None and (m := re.fullmatch(r"(#{1,6})\s+(.*?)\s*", line.text)) and m.group(2) == wanted_heading
        ]
        if len(heads) != 1:
            raise AmendError(f"{'no' if not heads else 'more than one'} heading '{wanted_heading}' in the document")
        first, level = heads[0]
        last: int = first
        for i in range(first + 1, len(lines)):
            head: re.Match[str] | None = re.match(r"(#{1,6})\s", lines[i].text) if lines[i].fence is None else None
            if lines[i].kind == "section" or (head and len(head.group(1)) <= level):
                break
            last = i
        return first, last
    wanted: list[str] = [line.rstrip() for line in (change.text or "").strip("\n").splitlines()]
    while wanted and not wanted[0]:
        wanted.pop(0)
    while wanted and not wanted[-1]:
        wanted.pop()
    if not wanted:
        raise AmendError("the text to change is empty")
    hits: list[int] = [
        i
        for i in range(len(lines) - len(wanted) + 1)
        if all(line.kind == "text" and line.text.rstrip() == w for line, w in zip(lines[i : i + len(wanted)], wanted, strict=True))
    ]
    if not hits:
        raise AmendError("the text was not found; copy whole lines exactly as they are in the document")
    if len(hits) > 1:
        raise AmendError("the text appears more than once; include more lines around it, or use --section")
    return hits[0], hits[0] + len(wanted) - 1


def _table_rows(lines: list[_Line]) -> set[int]:
    """Lines that belong to a table, also one whose rows do not start with `|`."""
    plain: list[str] = [line.text.strip() if line.kind == "text" and line.fence is None else "" for line in lines]
    rows: set[int] = {i for i, text in enumerate(plain) if text.startswith("|")}
    for i in range(1, len(plain)):
        if "|" in plain[i] and "|" in plain[i - 1] and _DELIMITER_RE.fullmatch(plain[i]):
            end: int = i
            while end + 1 < len(plain) and plain[end + 1] and not re.match(r"#{1,6}\s|>|[-*+]\s", plain[end + 1]):
                end += 1
            rows.update(range(i - 1, end + 1))
    return rows


def _widen(lines: list[_Line], first: int, last: int) -> tuple[int, int]:
    """Cover whole code fences, tables, quotes and list items, so the tags do not break them."""
    rows: set[int] = _table_rows(lines)

    def is_row(i: int) -> bool:
        return i in rows

    def is_quote(i: int) -> bool:
        return 0 <= i < len(lines) and lines[i].kind == "text" and lines[i].fence is None and lines[i].text.lstrip().startswith(">")

    def is_indented(i: int) -> bool:
        return lines[i].kind == "text" and bool(re.match(r"(?: {2,}|\t)\S", lines[i].text))

    before: tuple[int, int] | None = None
    while before != (first, last):
        before = (first, last)
        while first > 0 and lines[first].fence is not None and lines[first - 1].fence == lines[first].fence:
            first -= 1
        while last + 1 < len(lines) and lines[last].fence is not None and lines[last + 1].fence == lines[last].fence:
            last += 1
        while is_row(first) and is_row(first - 1):
            first -= 1
        while is_row(last) and is_row(last + 1):
            last += 1
        while is_quote(first) and is_quote(first - 1):
            first -= 1
        while is_quote(last) and is_quote(last + 1):
            last += 1
        if is_indented(first):
            up: int = first - 1
            while up > 0 and (is_indented(up) or not lines[up].text.strip()):
                up -= 1
            if up >= 0 and _LIST_RE.match(lines[up].text):
                first = up
            else:  # an indented code block, which may hold blank lines
                first = next(i for i in range(up, first + 1) if i >= 0 and is_indented(i))
                last = next((i for i in range(last + 1, len(lines)) if lines[i].text.strip() and not is_indented(i)), len(lines)) - 1
        if _LIST_RE.match(lines[first].text):
            down: int = last + 1
            while down < len(lines) and (is_indented(down) or not lines[down].text.strip()):
                if is_indented(down):
                    last = down
                down += 1
    while last > first and not lines[last].text.strip():
        last -= 1
    return first, last


def _clean_title(line: str) -> str:
    text: str = re.sub(r"^\s*(?:#+|[-*+]|\d+[.)]|>|\|)\s*", "", line).replace("**", "").strip(" |`")
    return text if len(text) <= 80 else text[:79].rstrip() + "…"


def add(text: str, change: Change) -> tuple[str, str]:
    """The document with the amendment added, and its number (`A3`)."""
    doc: Document = read(text)
    broken: list[tuple[int | None, str]] = structure_problems(doc)
    if broken:
        raise AmendError(f"fix the existing amendments first: {broken[0][1]}")
    if sum((change.text is not None, change.section is not None, change.replaces is not None, change.new)) != 1:
        raise AmendError("say what changes with exactly one of --text, --section, --replaces and --new")
    for value in (change.title, change.stage, change.now, change.why, change.by, change.approved_by):
        if _MARKER_RE.search(value):
            raise AmendError("a value contains an amendment marker; leave the markers out")
    if not change.now.strip() or not change.why.strip():
        raise AmendError("the new version and the reason must not be empty")
    if change.effect not in EFFECTS:
        raise AmendError(f"the effect must be one of: {', '.join(EFFECTS)}")
    if change.new != (change.effect == "adds") and change.replaces is None:
        raise AmendError("--new goes with --effect adds, and only with it")

    lines: list[_Line] = doc.lines
    out: list[str] = [line.text for line in lines]
    number: int = max((a.number for a in doc.amendments), default=0) + 1
    title: str = " ".join(change.title.split())
    if change.new:
        if not title:
            raise AmendError("an addition needs a --title")
    elif change.replaces is not None:
        earlier: Amendment | None = next((a for a in doc.amendments if a.number == change.replaces), None)
        if earlier is None:
            raise AmendError(f"there is no A{change.replaces} in this document")
        later: Amendment | None = next((a for a in doc.amendments if a.replaces == change.replaces), None)
        if later:
            raise AmendError(f"A{change.replaces} was already replaced by A{later.number}; use --replaces A{later.number}")
        title = title or earlier.fields["Changes"]
        group: tuple[int, ...] | None = next((g for g in doc.tags if change.replaces in g), None)
        if group:
            grown: tuple[int, ...] = (*group, number)
            swaps: dict[str, tuple[str, str]] = {
                "open": (f"<!-- amended: {_names(group)} -->", f"<!-- amended: {_names(grown)} -->"),
                "close": (f"<!-- /amended: {_names(group)} -->", f"<!-- /amended: {_names(grown)} -->"),
                "link": (_link(group), _link(grown)),
            }
            for i, line in enumerate(lines):
                if line.kind in swaps and line.text.rstrip() == swaps[line.kind][0]:
                    out[i] = swaps[line.kind][1]
    else:
        first, last = _widen(lines, *_find(doc, change))
        covered: list[_Line] = [line for line in lines[first : last + 1] if line.inside or line.kind == "open"]
        taken: tuple[int, ...] = (covered[0].inside or _numbers(covered[0].text)) if covered else ()
        if taken:
            raise AmendError(f"this text is already amended by A{taken[-1]}; use --replaces A{taken[-1]} and restate the whole block")
        title = title or _clean_title(lines[first].text if lines[first].fence is None else "a code block")
        tail: list[str] = [f"<!-- /amended: A{number} -->", _link((number,))]
        if last + 1 < len(lines) and lines[last + 1].text.strip():
            tail.append("")
        out[last + 1 : last + 1] = tail
        out.insert(first, f"<!-- amended: A{number} -->")

    values: dict[str, str] = {
        "Changes": title,
        "Date and stage": change.stage,
        "Now": change.now,
        "Why": change.why,
        "By": change.by,
        "Approved by": change.approved_by,
        "Effect": change.effect,
        "Replaces": f"A{change.replaces}" if change.replaces is not None else "none",
    }
    entry: list[str] = [f'<a id="a{number}"></a>', f"### A{number}", *(_value(label, values[label]) for label in LABELS)]
    if any(line.kind == "section" for line in lines):
        end: int = max(i for i, line in enumerate(out) if line.rstrip() == END)
        out[end:end] = ["", *entry]
    else:
        while out and not out[-1].strip():
            out.pop()
        out += ["", START, HEADING, "", *entry, END]
    result: str = "\n".join(out) + "\n"
    after: Document = read(result)
    if structure_problems(after) or _wording(after) != _wording(doc) or number not in [a.number for a in after.amendments]:
        raise AmendError("an amendment written here could not be read back, for example because a code fence is never closed; nothing was changed")
    return result, f"A{number}"


# ── Saved originals ──────────────────────────────────────────────────────────


def save_originals(folder: Path) -> list[str]:
    """Copy the approved documents into `original/`. A tweak or bug has none. Raises OSError, leaving nothing behind."""
    target: Path = folder / ORIGINALS
    if target.exists():
        shutil.rmtree(target)
    if any((folder / name).exists() for name in LIGHTWEIGHT):
        return []
    names: list[str] = [name for name in (*FROZEN, *AMENDABLE) if (folder / name).is_file()]
    if not names:
        return []
    try:
        target.mkdir()
        for name in names:
            shutil.copyfile(folder / name, target / name)
    except OSError:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return names


def drop_originals(folder: Path) -> None:
    """The specs go back to drafts: the next kickoff saves them again."""
    shutil.rmtree(folder / ORIGINALS, ignore_errors=True)


# ── Checking ─────────────────────────────────────────────────────────────────


def _git(root: Path, *args: str) -> str | None:
    try:
        done: subprocess.CompletedProcess[bytes] = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode("utf-8", errors="replace")


@dataclass
class _Seen:
    """Entries with the same text. Two blocks may be amended in the same words, so there can be several."""

    number: int
    count: int = 0
    replaces: set[object] = field(default_factory=set)  # the entry each one replaces, or None
    originals: set[object] = field(default_factory=set)  # the wording each one's tags enclose


def _group(doc: Document) -> dict[tuple[str, ...], _Seen]:
    """The entries of one version. Numbers are not kept, because a merge may change them; an ambiguous number says nothing."""
    numbers: list[int] = [a.number for a in doc.amendments]
    tagged: list[int] = [n for group in doc.tags for n in group]
    out: dict[tuple[str, ...], _Seen] = {}
    for entry in doc.amendments:
        seen: _Seen = out.setdefault(entry.identity, _Seen(entry.number))
        seen.count += 1
        if entry.fields.get("Replaces") == "none":
            seen.replaces.add(None)
        elif entry.replaces is not None and numbers.count(entry.replaces) == 1:
            seen.replaces.add(next(a.identity for a in doc.amendments if a.number == entry.replaces))
        if numbers.count(entry.number) == 1 and tagged.count(entry.number) == 1 and entry.number in doc.originals:
            seen.originals.add(tuple(line.rstrip() for line in doc.originals[entry.number].split("\n") if line.strip()))
    return out


@dataclass
class _History:
    copies: dict[str, str] = field(default_factory=dict)  # document → its first committed copy
    entries: dict[str, dict[tuple[str, ...], _Seen]] = field(default_factory=dict)  # document → every committed entry
    restarted: str | None = None  # commit of a kickoff that replaced an earlier one


def _archived(root: Path, commit: str, name: str) -> set[str]:
    listed: str = _git(root, "ls-tree", "--name-only", commit, "./.cicadas/archive/") or ""
    return {folder for path in listed.splitlines() if _STAMP_RE.sub("", folder := path.rstrip("/").rsplit("/", 1)[-1]) == name}


def _history(root: Path, name: str) -> _History | None:
    """What this build committed, or None without git."""
    folder: str = f".cicadas/active/{name}"
    log: str | None = _git(
        root, "-c", "core.quotePath=false", "log", "--reverse", "--topo-order", "--full-history", "--raw", "--no-abbrev", "--no-renames",
        "--relative", "--root", "--format=%x01%H %P", "--", folder,
    )
    if log is None:
        return None
    found = _History()
    for block in log.split("\x01")[1:]:
        head, *rows = block.splitlines()
        commit, *parents = head.split()
        changes: list[tuple[str, str, str]] = []  # status, blob, path inside the build folder
        for row in rows:
            if row.startswith(":") and "\t" in row:
                meta, path = row.split("\t", 1)
                changes.append((meta.split()[4][0], meta.split()[3], path.removeprefix(folder + "/")))
        if any(status == "A" and path.startswith(f"{ORIGINALS}/") for status, _, path in changes):
            parent: str | None = parents[0] if parents else None
            if parent is None or _git(root, "cat-file", "-e", f"{parent}:./{folder}") is None:
                before: set[str] = _archived(root, parent, name) if parent else set()
                unarchived: bool = bool(before - _archived(root, commit, name))
                if not unarchived:
                    found = _History(restarted=commit[:7] if found.copies and not before else None)
        for status, blob, path in changes:
            if status == "D":
                continue
            if path.startswith(f"{ORIGINALS}/"):
                found.copies.setdefault(path.removeprefix(f"{ORIGINALS}/"), _git(root, "cat-file", "blob", blob) or "")
            elif path in AMENDABLE:
                for identity, version in _group(read(_git(root, "cat-file", "blob", blob) or "")).items():
                    seen: _Seen = found.entries.setdefault(path, {}).setdefault(identity, _Seen(version.number))
                    seen.count = max(seen.count, version.count)
                    seen.replaces |= version.replaces
                    seen.originals |= version.originals
    return found


def sentence(remark: str) -> str:
    """A remark as a sentence; a file name at the start keeps its case."""
    return (remark if remark.split(" ", 1)[0].endswith(".md") else remark[0].upper() + remark[1:]) + "."


def _text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n")


def _first_difference(old: list[tuple[int, str]], new: list[tuple[int, str]]) -> tuple[int | None, str] | None:
    for (_, was), (line, now) in zip(old, new, strict=False):
        if was != now:
            return line, f"the original wording was changed without an amendment. It was: {was.strip()[:120]}"
    if len(old) > len(new):
        return None, f"original wording was removed without an amendment. It was: {old[len(new)][1].strip()[:120]}"
    if len(new) > len(old):
        return new[len(old)][0], "text was added without an amendment"
    return None


def compare(name: str, original: str, current: str) -> list[Problem]:
    """Silent edits in one document, given the saved copy and the current text."""
    if name in FROZEN:
        old, new = ([(i, line) for i, line in enumerate(text.rstrip("\n").split("\n"), 1)] for text in (original, current))
        difference = _first_difference(old, new)
        return [Problem(name, f"this document is frozen, but {difference[1]}", difference[0])] if difference else []
    was: Document = read(original)
    now: Document = read(current)
    old, new = ([(line.number, line.text.rstrip()) for line in doc.lines if line.kind == "text" and line.text.strip()] for doc in (was, now))
    found: list[Problem] = [Problem(name, message, line) for line, message in structure_problems(now)]
    difference = _first_difference(old, new)
    if difference:
        found.insert(0, Problem(name, difference[1], difference[0]))
    return found


def problems(folder: Path, root: Path) -> tuple[list[Problem], list[str]]:
    """(failures, remarks) about silent edits in a build folder, active or archived."""
    saved: Path = folder / ORIGINALS
    history: _History | None = _history(root, _STAMP_RE.sub("", folder.name))
    copies: list[str] = sorted(p.name for p in saved.iterdir() if p.is_file()) if saved.is_dir() else []
    if not copies and not (history and history.copies):
        return [], ["original not saved, so changes to the specs cannot be checked"]
    failures: list[Problem] = []
    remarks: list[str] = []
    committed: dict[str, str] = history.copies if history else {}
    if history is None:
        remarks.append("git history is not available, so the saved originals were not checked against it")
    elif history.restarted:
        remarks.append(f"a new kickoff in commit {history.restarted} replaced an earlier saved original")
    for name in sorted(set(copies) | set(committed)):
        if name not in copies:
            failures.append(Problem(name, "the saved original was removed"))
            continue
        original: str = _text(saved / name)
        if name in committed and committed[name].replace("\r\n", "\n") != original:
            failures.append(Problem(name, "the saved original was changed after kickoff"))
            original = committed[name].replace("\r\n", "\n")
        elif history is not None and name not in committed:
            remarks.append(f"the saved original of {name} is not committed yet")
        if not (folder / name).is_file():
            failures.append(Problem(name, "the document was removed after kickoff"))
            continue
        current: str = _text(folder / name)
        failures += compare(name, original, current)
        present: dict[tuple[str, ...], _Seen] = _group(read(current))
        for identity, before in (history.entries.get(name, {}) if history else {}).items():
            now: _Seen | None = present.get(identity)
            if now is None or now.count < before.count:
                failures.append(Problem(name, f"amendment A{before.number} was changed or removed after it was committed"))
                continue
            if now.replaces and not before.replaces <= now.replaces:
                failures.append(Problem(name, f"the Replaces line of A{now.number} was changed after it was committed"))
            if now.originals and not before.originals <= now.originals:
                failures.append(Problem(name, f"the tags of A{now.number} were moved to other wording after it was committed"))
    late: list[str] = [n for n in (*FROZEN, *AMENDABLE) if (folder / n).is_file() and n not in copies and n not in committed]
    remarks += [f"{name} was added after kickoff, so it has no saved original" for name in late]
    return failures, remarks
