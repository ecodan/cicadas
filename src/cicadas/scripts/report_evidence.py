# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Records and rules behind `cicadas.py report`.

`load` reads an initiative folder, the registry, the ledger and local git into a
`Build`. `evaluate_gates` and `evaluate_stages` are pure: they turn a `Build`
into states, each with the record that proves it. Unclear evidence is never
read as done. Git is only read.
"""

import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from build_record import CHECKS_FILE, blocking_reviews, latest_verdicts, parse_verdict, read_lines
from get_events import get_events
from utils import get_default_branch, parse_partitions_dag

DONE: str = "done"
OPEN: str = "open"
SKIPPED: str = "skipped"
NO_RECORD: str = "no record"
CURRENT: str = "current"
NOT_REACHED: str = "not reached"

WHOLE_BUILD: str = "*"
UNIT: str = ""  # the single unit of a build with no known partitions

ARCHIVE_RE: re.Pattern[str] = re.compile(r"^(\d{8})-?(\d{6})-(.+)$")
REVIEW_LEFTOVERS: frozenset[str] = frozenset({"review.md", "security-review.md", "reviews", "events.jsonl"})
FEAT_RE: re.Pattern[str] = re.compile(r"feat/[A-Za-z0-9_-]+(?:[./][A-Za-z0-9_-]+)*")
SPEC_FILES: tuple[str, ...] = (
    "tasks.md",
    "tweaklet.md",
    "buglet.md",
    "prd.md",
    "technical-brief.md",
    "tech-design.md",
    "approach.md",
)


@dataclass(frozen=True)
class Evidence:
    state: str  # done | open | skipped | no record
    text: str  # shown on the page, unescaped
    source: str  # e.g. "tasks.md:12", "commit 1110319"
    covers: tuple[str, ...] = ()  # partitions; WHOLE_BUILD covers all; empty covers none
    decisive: bool = False
    context: bool = False  # quoted only; never sets the state
    started: bool = False  # positive evidence that the stage began
    pending: bool = False  # could not be known yet
    url: str | None = None
    line: int | None = None  # task line this evidence quotes


@dataclass(frozen=True)
class Rule:
    kind: str  # key in RESOLVERS
    patterns: tuple[str, ...] = ()  # gate names, used by "task"
    verbs: tuple[str, ...] = ()  # words that may lead the name
    bare: bool = False  # the name may stand without a verb
    commands: tuple[str, ...] = ()  # backticked commands that name the gate
    joiners: tuple[str, ...] = ("and", "plus", "in", "on", "with", "against")
    narrowable: bool = False  # a path, file or filter makes it a partial run


@dataclass(frozen=True)
class Gate:
    id: str
    label: str
    rules: tuple[Rule, ...]
    per_partition: bool = False


@dataclass(frozen=True)
class Result:  # used for gates and stages
    label: str
    state: str
    evidence: tuple[Evidence, ...]
    id: str = ""


@dataclass(frozen=True)
class Task:
    line: int
    section: str
    checked: bool
    text: str


@dataclass(frozen=True)
class Merge:
    sha: str
    subject: str
    time: datetime
    on_default: bool
    brought_archive: bool = False


@dataclass
class Record:
    name: str
    status: str  # read | missing | malformed
    note: str = ""


@dataclass
class GitFacts:
    available: bool = False
    default_branch: str = "main"
    head: str = ""
    archive_commit: str | None = None
    canon_files: tuple[str, ...] = ()
    other_archives_added: bool = False
    on_default: bool = False
    merges: tuple[Merge, ...] = ()
    web_url: str | None = None


@dataclass
class Build:
    name: str
    kind: str  # initiative | tweak | bug
    location: str  # draft | active | archive
    folder: Path
    final_branch: str
    spec_file: str
    partitions: tuple[str, ...] = ()
    tasks: tuple[Task, ...] = ()
    events: tuple[dict, ...] = ()
    registered_branches: tuple[str, ...] = ()
    intent: str = ""
    summary: str = ""
    kickoff: datetime | None = None
    archived_at: datetime | None = None
    pr_on_initiatives: bool | None = None
    review: str | None = None
    git: GitFacts = field(default_factory=GitFacts)
    records: list[Record] = field(default_factory=list)


# ── Task instructions ────────────────────────────────────────────────────────

_PYTEST_FULL: str = r"(?:uv run )?(?:python3? -m )?pytest(?: -(?:q|v|vv))*"

GATES: tuple[Gate, ...] = (
    Gate(
        "tests",
        "Tests",
        (
            Rule(
                "task",
                (r"(?:(?:the|full|whole|entire|complete|all|existing|unit|test|project)\s+)*(?:suite|tests)", r"pytest"),
                verbs=("run",),
                commands=(_PYTEST_FULL,),
                joiners=("and", "plus"),
                narrowable=True,
            ),
        ),
        per_partition=True,
    ),
    Gate(
        "lint",
        "Lint",
        (
            Rule(
                "task",
                (r"ruff(?:\s+check(?:\s+(?:src|tests)/?(?=\s|$))*)?", r"lint"),
                verbs=("run",),
                commands=(r"(?:source \S+ && )?(?:uv run )?ruff check(?:\s.*)?", r"ruff|lint"),
            ),
        ),
        per_partition=True,
    ),
    Gate(
        "code-review",
        "Deep code review",
        (
            Rule("verdict"),
            Rule("task", (r"code review",), verbs=("run",)),
        ),
        per_partition=True,
    ),
    Gate("security", "Security review", (Rule("task", (r"security review",), verbs=("run", "perform", "complete"), bare=True),)),
    Gate("alignment", "Requirement alignment", (Rule("task", (r"requirements? alignment",), verbs=("check", "verify", "confirm"), bare=True),)),
    Gate("qa", "QA testing", (Rule("task", (r"QA testing",), verbs=("run", "perform", "complete"), bare=True),)),
    Gate("reflect", "Reflect", (Rule("task", (r"reflect",), verbs=("run",), bare=True),), per_partition=True),
    Gate(
        "docs",
        "Docs update",
        (
            Rule("task", (r"update-docs(?:\s+skill)?",), verbs=("run",)),
            Rule("task", (r"docs", r"documentation"), verbs=("update",)),
        ),
    ),
    Gate("manual", "Manual verification", (Rule("task", (r"manual (?:verification|testing)",), verbs=("run", "perform", "complete"), bare=True),)),
    Gate(
        "canon",
        "Canon synthesis",
        (
            Rule("canon_commit"),
            Rule("task", (r"canon",), verbs=("update", "synthesize")),
        ),
    ),
    Gate("final-pr", "Final PR", (Rule("final_pr"),)),
)

_SKIP_RE: re.Pattern[str] = re.compile(r"(?:^|\s)(?:—|–|-{1,2})\s*skipped:\s*(\S.*?)\s*$", re.IGNORECASE)
_ID_COMMENT_RE: re.Pattern[str] = re.compile(r"<!--.*?-->")
_SPAN_RE: re.Pattern[str] = re.compile(r"`([^`]*)`")
_SLOT_RE: re.Pattern[str] = re.compile("\x00(\\d+)\x00")
_SEPARATOR_RE: re.Pattern[str] = re.compile(r"\s*(?:,\s*(?:and\s+|plus\s+)?|\+\s*|and\s+|plus\s+)", re.IGNORECASE)
_TEST_COMMAND_RE: re.Pattern[str] = re.compile(r"\b(?:pytest|unittest)\b")
_LIMIT_RE: re.Pattern[str] = re.compile(
    r"\.py\b|::|(?:^|\s)(?:-k|--lf|--last-failed|--deselect|--ignore)\b|\bonly\b|\bexcept\b|\bexcluding\b|\btest_[A-Za-z0-9*]", re.IGNORECASE
)
_TEST_ROOTS: frozenset[str] = frozenset({"tests", "./tests", "test"})


def _is_limited(text: str) -> bool:
    """True if a test run is narrowed to a file, path, module or filter."""
    text = re.sub(r"\bsource \S+\s*&&", "", text)
    if _LIMIT_RE.search(text):
        return True
    for token in text.split():
        token = token.strip("`'\"()[],.;:")
        if "/" in token and not re.match(r"^[A-Za-z_]+=", token) and token.rstrip("/") not in _TEST_ROOTS:
            return True
    pytest_args: re.Match[str] | None = re.search(r"\bpytest\b([^`]*)", text)
    if pytest_args:
        if re.search(r"\s-m\s", pytest_args.group(1)):  # a marker filter
            return True
        for arg in pytest_args.group(1).split():
            if not re.match(r"^[A-Za-z0-9_./]", arg):
                break
            return True
    module: re.Match[str] | None = re.search(r"\bunittest\s+([^\s`]+)", text)
    return bool(module and module.group(1) != "discover" and not module.group(1).startswith("-"))


def split_skip(text: str) -> tuple[str, str | None]:
    """Split a task line into its instruction and the reason it was skipped."""
    plain: str = _ID_COMMENT_RE.sub("", text).strip()
    match: re.Match[str] | None = _SKIP_RE.search(plain)
    if not match:
        return plain, None
    return plain[: match.start()].strip(), match.group(1)


def _name_end(rule: Rule, text: str, pos: int, in_list: bool) -> int | None:
    """End offset if `rule` names its gate at `pos`, else None."""
    joiners: str = "|".join(rule.joiners)
    end_of_name: str = (
        r"(?=$|\s*[,;:!?()\[\]—–+]|\.(?:\s|$)|\s+-{1,2}\s|\s+in full\b"
        rf"|\s+(?:{joiners})\b)"
    )
    verbs: str = "|".join(rule.verbs)
    if in_list:
        lead: str = ""
    elif not verbs:
        lead = ""
    elif rule.bare:
        lead = rf"(?:(?:{verbs})\s+)?"
    else:
        lead = rf"(?:{verbs})\s+"
    for name in rule.patterns:
        found: re.Match[str] | None = re.compile(rf"{lead}(?:the\s+)?(?:{name}){end_of_name}", re.IGNORECASE).match(text, pos)
        if found:
            return found.end()
    return None


def _skip_group(text: str, pos: int) -> int:
    """Offset just past the bracket group opening at `pos`."""
    depth: int = 0
    for i in range(pos, len(text)):
        if text[i] in "([":
            depth += 1
        elif text[i] in ")]":
            depth -= 1
            if not depth:
                return i + 1
    return len(text)


def leading_gates(instruction: str, gates: tuple[Gate, ...]) -> dict[str, Rule]:
    """Gates named by the task's own leading instruction, with the matching rule.

    `Run` may take a list; it is read item by item and stops at the first item
    that is neither a gate name nor a command in backticks. Nothing after `;`,
    `:` or "then" is read for gate names. A narrowed test run proves nothing.
    """
    spans: list[str] = []

    def mask(match: re.Match[str]) -> str:
        spans.append(match.group(1).strip())
        return f"\x00{len(spans) - 1}\x00"

    text: str = _SPAN_RE.sub(mask, instruction.replace("**", "")).strip()

    def unmask(part: str) -> str:
        return _SLOT_RE.sub(lambda m: f"`{spans[int(m.group(1))]}`", part)

    rules: list[tuple[str, Rule]] = [(g.id, r) for g in gates for r in g.rules if r.kind == "task"]
    found: dict[str, Rule] = {}
    narrowed: set[str] = set()
    run: re.Match[str] | None = re.match(r"run\s+", text, re.IGNORECASE)

    if not run:  # only tasks that start with "Run" can name a narrowable gate
        return {gate_id: rule for gate_id, rule in rules if _name_end(rule, text, 0, in_list=False) is not None}
    pos = run.end()
    listable: list[tuple[str, Rule]] = [(g, r) for g, r in rules if "run" in r.verbs]
    while pos < len(text):
        slot: re.Match[str] | None = _SLOT_RE.match(text, pos)
        items: set[str] = set()
        if slot:
            command: str = spans[int(slot.group(1))]
            for gate_id, rule in listable:
                named: bool = any(re.fullmatch(p, command, re.IGNORECASE) for p in (*rule.commands, *rule.patterns))
                if named:
                    items.add(gate_id)
                    found[gate_id] = rule
            if not items and _TEST_COMMAND_RE.search(command) and _is_limited(command):
                narrowed |= {g for g, r in listable if r.narrowable}
            pos = slot.end()
        else:
            ends: list[int] = []
            for gate_id, rule in listable:
                end_at: int | None = _name_end(rule, text, pos, in_list=True)
                if end_at is not None:
                    items.add(gate_id)
                    found[gate_id] = rule
                    ends.append(end_at)
            if not ends:
                break
            pos = max(ends)
        narrow_here: set[str] = {g for g in items if found[g].narrowable}
        in_full: re.Match[str] | None = re.compile(r"\s+in full\b", re.IGNORECASE).match(text, pos)
        if in_full:
            pos = in_full.end()
        while group := re.compile(r"\s*(?=[(\[])").match(text, pos):
            close: int = _skip_group(text, group.end())
            narrowed |= _narrowed_by(unmask(text[group.end() + 1 : close - 1]), narrow_here, found)
            pos = close
        narrowed |= _narrowed_by(unmask(_tail(text, pos)), narrow_here, found)
        separator: re.Match[str] | None = _SEPARATOR_RE.match(text, pos)
        if not separator or separator.end() == pos:
            break
        pos = separator.end()
    return {g: r for g, r in found.items() if g not in narrowed}


def _narrowed_by(segment: str, named_here: set[str], found: dict[str, Rule]) -> set[str]:
    """Gates disproved by the text after an item: a path, file or filter.

    Text after the test name counts whatever it is; text after another item
    counts only if it quotes a test command.
    """
    segment = re.sub(r"`[^`]*\bruff\b[^`]*`", "", segment)  # lint paths do not narrow tests
    if not _is_limited(segment):
        return set()
    if named_here:
        return named_here
    return {g for g, r in found.items() if r.narrowable} if _TEST_COMMAND_RE.search(segment) else set()


def _tail(text: str, pos: int) -> str:
    """What follows an item after a colon or dash, up to the end of the clause."""
    lead: re.Match[str] | None = re.compile(r"\s*(?::|—|–|\s-{1,2}\s)\s*").match(text, pos)
    return re.split(r";|\bthen\b|\.\s", text[lead.end() :])[0] if lead else ""


# ── Reading ──────────────────────────────────────────────────────────────────


def _read(records: list[Record], path: Path) -> str | None:
    """Return the file's text, recording it as read, missing or malformed."""
    if not path.is_file():
        records.append(Record(path.name, "missing"))
        return None
    try:
        data: bytes = path.read_bytes()
    except OSError as error:
        records.append(Record(path.name, "malformed", f"cannot be read: {error.strerror}"))
        return None
    try:
        text: str = data.decode("utf-8")
        records.append(Record(path.name, "read"))
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
        records.append(Record(path.name, "malformed", "not valid UTF-8"))
    return text


def _read_json(records: list[Record], path: Path, shape: dict[str, type] | None = None) -> dict:
    """Read a JSON object; keys named in `shape` must have that type when present."""
    text: str | None = _read(records, path)
    if text is None:
        return {}
    try:
        value: object = json.loads(text)
    except (ValueError, RecursionError):
        records[-1] = Record(path.name, "malformed", "invalid JSON")
        return {}
    if not isinstance(value, dict) or any(value.get(key) is not None and not isinstance(value[key], kind) for key, kind in (shape or {}).items()):
        records[-1] = Record(path.name, "malformed", "unexpected shape")
        return {}
    return value


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed: datetime = datetime.fromisoformat(value)
    except ValueError:
        return None
    parsed = parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return parsed.replace(microsecond=0)  # commit times have whole seconds


def _stamp(date: str, clock: str) -> datetime | None:
    try:
        return datetime.strptime(date + clock, "%Y%m%d%H%M%S").replace(tzinfo=UTC)
    except ValueError:
        return None


def _children(path: Path) -> dict[str, Path]:
    return {p.name: p for p in path.iterdir() if p.is_dir()} if path.is_dir() else {}


def _find(name: str, registry_dir: Path, registry: dict, drafts: bool = True) -> tuple[str, str, Path] | None:
    """Locate (name, location, folder). Names are matched against directory listings."""
    active: Path | None = _children(registry_dir / "active").get(name)
    registered: bool = name in _dict(registry.get("initiatives"))
    held: set[str] = {p.name for p in active.iterdir()} if active else set()
    if active and (registered or held - REVIEW_LEFTOVERS):
        return name, "active", active
    draft: Path | None = _children(registry_dir / "drafts").get(name) if drafts else None
    if draft:
        return name, "draft", draft
    archives: list[tuple[str, str, Path]] = []
    folders: dict[str, Path] = _children(registry_dir / "archive")
    for folder_name, folder in folders.items():
        match: re.Match[str] | None = ARCHIVE_RE.match(folder_name)
        if match and match.group(3) == name:
            archives.append((match.group(1) + match.group(2), folder_name, folder))
    if archives:
        newest: Path = max(archives)[2]
        # a review written by hand after archiving must not hide the archive's records
        if not (active and held - {"events.jsonl"}) or (newest / CHECKS_FILE).is_file():
            return name, "archive", newest
    exact: re.Match[str] | None = ARCHIVE_RE.match(name)
    if exact and name in folders:
        return exact.group(3), "archive", folders[name]
    return (name, "active", active) if active and held - {"events.jsonl"} else None


def find_folder(name: str, root: Path, drafts: bool = True) -> Path | None:
    """The folder of a draft, active or archived build; `drafts=False` leaves drafts out."""
    registry: dict = _read_json([], root / ".cicadas" / "registry.json", {"initiatives": dict})
    found: tuple[str, str, Path] | None = _find(name, root / ".cicadas", registry, drafts)
    return found[2] if found else None


def parse_tasks(text: str) -> tuple[Task, ...]:
    """Task lines with their `##` section. Commented and fenced lines are ignored."""
    # Blank out multi-line comments but keep line numbers.
    text = re.sub(
        r"<!--.*?-->",
        lambda m: "\n" * m.group(0).count("\n") if "\n" in m.group(0) else m.group(0),
        text,
        flags=re.DOTALL,
    )
    tasks: list[Task] = []
    section: str = ""
    fenced: bool = False
    for number, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        match: re.Match[str] | None = re.match(r"\s*[-*] \[([ xX])\]\s+(.*\S)", line)
        if match:
            tasks.append(Task(number, section, match.group(1) != " ", match.group(2)))
    return tuple(tasks)


def _section_partitions(section: str) -> list[str]:
    names: list[str] = FEAT_RE.findall(section)
    if names:
        return names
    return [section] if section.startswith("Partition") else []


def _git(root: Path, *args: str) -> str | None:
    """Run a read-only git command; None on any failure."""
    try:
        return (
            subprocess.run(
                ["git", "-C", str(root), *args],
                capture_output=True,
                check=True,
                timeout=30,
            )
            .stdout.decode("utf-8", errors="replace")
            .strip()
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _web_url(remote: str) -> str | None:
    """`https://host/owner/repo` from an origin address, without any user name or token."""
    match: re.Match[str] | None = re.match(
        r"^(?:(?P<scheme>https?|ssh|git)://(?:[^/@]*@)?(?P<host>[\w.-]+)(?P<port>:\d+)?/"
        r"|(?:[\w.-]+@)(?P<scp>[\w.-]+):)"
        r"(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?/?$",
        remote,
    )
    if not match:
        return None
    host: str = match.group("host") or match.group("scp")
    if match.group("scheme") in ("http", "https"):
        host += match.group("port") or ""
    return f"https://{host}/{match.group('owner')}/{match.group('repo')}"


def _git_facts(root: Path, build: Build) -> GitFacts:
    if _git(root, "rev-parse", "--git-dir") is None:
        return GitFacts()
    default: str = get_default_branch()
    facts = GitFacts(available=True, default_branch=default, head=_git(root, "rev-parse", "--short", "HEAD") or "")
    facts.web_url = _web_url(_git(root, "remote", "get-url", "origin") or "")

    def existing(*names: str) -> list[str]:
        return [n for n in names if _git(root, "rev-parse", "--verify", "--quiet", f"{n}^{{commit}}")]

    defaults: list[str] = existing(f"refs/heads/{default}", f"refs/remotes/origin/{default}")
    refs: list[str] = (
        existing(
            "HEAD",
            f"refs/heads/initiative/{build.name}",
            f"refs/remotes/origin/initiative/{build.name}",
        )
        + defaults
    )
    if not refs:
        return facts

    if build.location == "archive":
        relative: str = build.folder.relative_to(root).as_posix()
        added: str = _git(root, "log", *refs, "--no-renames", "--diff-filter=A", "--format=%H", "--", relative) or ""
        if added:
            facts.archive_commit = added.split()[-1]
            changes: str = _git(root, "show", "--no-renames", "--name-status", "--format=", facts.archive_commit) or ""
            canon: list[str] = []
            for line in changes.splitlines():
                status, _, path = line.partition("\t")
                if status in ("A", "M") and re.search(r"(?:^|/)\.cicadas/canon/.*\.md$", path):
                    if not path.endswith("/repo-context.md"):
                        canon.append(path)
                archived: re.Match[str] | None = re.search(r"(?:^|/)\.cicadas/archive/([^/]+)/", path)
                if status == "A" and archived and archived.group(1) != build.folder.name:
                    facts.other_archives_added = True
            facts.canon_files = tuple(canon)
        facts.on_default = any(_git(root, "cat-file", "-e", f"{ref}:./{relative}") is not None for ref in defaults)

    on_default: set[str] = set((_git(root, "log", *defaults, "--merges", "--format=%H") or "").split()) if defaults else set()
    merges: list[Merge] = []
    final: re.Pattern[str] = _pr_subject(build.final_branch)
    for line in (_git(root, "log", *refs, "--merges", "--format=%H%x09%ct%x09%s") or "").splitlines():
        sha, seconds, subject = (line.split("\t", 2) + ["", ""])[:3]
        if not seconds.isdigit():
            continue
        brought: bool = bool(
            facts.archive_commit
            and final.match(subject)
            and _git(root, "merge-base", "--is-ancestor", facts.archive_commit, f"{sha}^2") is not None
            and _git(root, "merge-base", "--is-ancestor", facts.archive_commit, f"{sha}^1") is None
        )
        merges.append(Merge(sha, subject, datetime.fromtimestamp(int(seconds), UTC), sha in on_default, brought))
    facts.merges = tuple(merges)
    return facts


def _pr_subject(branch: str) -> re.Pattern[str]:
    return re.compile(rf"^Merge pull request #(\d+) from [^/\s]+/{re.escape(branch)}$")


def load(name: str, root: Path) -> Build | None:
    """Read everything recorded about a build, or None if there is no such build."""
    registry_dir: Path = root / ".cicadas"
    records: list[Record] = []
    registry: dict = _read_json(records, registry_dir / "registry.json", {"initiatives": dict, "branches": dict})
    found: tuple[str, str, Path] | None = _find(name, registry_dir, registry)
    if not found:
        return None
    name, location, folder = found

    index: dict = _read_json(records, registry_dir / "index.json", {"entries": list})
    metadata: dict = {}
    if location == "archive":
        metadata = _read_json(records, folder / ".cicadas_metadata.json", {"registry_entry": dict, "associated_branches": dict})
        entry: dict = _dict(metadata.get("registry_entry"))
        branches: dict = _dict(metadata.get("associated_branches"))
    else:
        entry = _dict(_dict(registry.get("initiatives")).get(name)) if location == "active" else {}
        branches = {k: v for k, v in _dict(registry.get("branches")).items() if _dict(v).get("initiative") == name}

    present: set[str] = {p.name for p in folder.iterdir() if p.is_file()}
    if "tweaklet.md" in present:
        kind: str = "tweak"
    elif "buglet.md" in present:
        kind = "bug"
    elif present & set(SPEC_FILES):
        kind = "initiative"
    else:
        prefixes: set[str] = {b.split("/")[0] for b in branches}
        kind = "tweak" if "tweak" in prefixes else "bug" if "fix" in prefixes else "initiative"
    final_branch: str = {"tweak": "tweak", "bug": "fix", "initiative": "initiative"}[kind] + f"/{name}"
    spec_file: str = {"tweak": "tweaklet.md", "bug": "buglet.md", "initiative": "tasks.md"}[kind]

    build = Build(name, kind, location, folder, final_branch, spec_file, records=records)
    build.intent = entry.get("intent") if isinstance(entry.get("intent"), str) else ""
    build.registered_branches = tuple(branches)
    build.tasks = parse_tasks(_read(records, folder / spec_file) or "")
    build.review = _read(records, folder / "review.md")

    lifecycle: dict = _read_json(records, folder / "lifecycle.json", {"pr_boundaries": dict})
    boundary: object = _dict(lifecycle.get("pr_boundaries")).get("initiatives")
    build.pr_on_initiatives = boundary if isinstance(boundary, bool) else None
    if records[-1].status == "missing":
        records[-1].note = "PR boundaries not recorded"

    build.events = _load_events(records, name, folder)
    kicked: list[datetime] = [t for e in build.events if e.get("type") == "initiative.kicked_off" and (t := _time(e.get("timestamp")))]
    build.kickoff = kicked[0] if kicked else _time(entry.get("created_at"))
    if location == "archive":
        stamp: re.Match[str] | None = ARCHIVE_RE.match(folder.name)
        parts: list[str] = str(metadata.get("timestamp", "")).split("-")
        build.archived_at = (_stamp(parts[0], parts[1]) if len(parts) == 2 else None) or (_stamp(stamp.group(1), stamp.group(2)) if stamp else None)

    if kind == "initiative":
        approach: str | None = _read(records, folder / "approach.md")
        partitions: list[str] = []
        if approach is not None:
            declared: list[dict] = parse_partitions_dag(folder / "approach.md")
            if "```yaml partitions" in approach and not declared:
                records[-1] = Record("approach.md", "malformed", "partitions block could not be read")
            partitions += [str(p["name"]) for p in declared]
        partitions += [b for b in branches if b.startswith("feat/")]
        for task in build.tasks:
            partitions += _section_partitions(task.section)
        build.partitions = tuple(dict.fromkeys(partitions))
    else:
        build.partitions = (final_branch,)

    build.summary = _index_summary(index, build)
    build.git = _git_facts(root, build)
    records.append(Record("git", "read" if build.git.available else "missing", "" if build.git.available else "git evidence is unavailable"))
    return build


def _load_events(records: list[Record], name: str, folder: Path) -> tuple[dict, ...]:
    path: Path = folder / "events.jsonl"
    text: str | None = _read(records, path)
    if text is None:
        return ()
    try:
        events: list[dict] = get_events(name, folder=folder)
    except (OSError, RecursionError):
        records[-1] = Record(path.name, "malformed", "could not be read")
        return ()
    bad: int = sum(1 for line in text.split("\n") if line.strip()) - len(events)
    if bad > 0:
        records[-1] = Record(path.name, "malformed", f"{bad} lines could not be read")
    return tuple(events)


def _index_summary(index: dict, build: Build) -> str:
    """Summary of the last ledger entry that falls within this build."""
    summary: str = ""
    for item in index.get("entries") or []:
        entry: dict = _dict(item)
        if entry.get("branch") not in (build.name, f"initiative/{build.name}", build.final_branch):
            continue
        when: datetime | None = _time(entry.get("timestamp"))
        if not (when and build.kickoff and when >= build.kickoff):
            continue
        if build.archived_at and when > build.archived_at + timedelta(hours=1):
            continue
        summary = str(entry.get("summary", ""))
    return summary


# ── Evidence ─────────────────────────────────────────────────────────────────


def _covers(build: Build, section: str) -> tuple[str, ...]:
    if build.kind != "initiative":
        return (build.final_branch,)
    if not build.partitions:
        return (UNIT,)
    if section.lower().startswith("initiative boundary"):
        return (WHOLE_BUILD,)
    return tuple(p for p in _section_partitions(section) if p in build.partitions)


def _task_evidence(build: Build, task: Task, state: str, note: str) -> Evidence:
    return Evidence(
        state,
        f"{note}: {_ID_COMMENT_RE.sub('', task.text).strip()}",
        f"{build.spec_file}:{task.line}",
        covers=_covers(build, task.section),
        line=task.line,
        started=task.checked,
    )


def _resolve_task(build: Build, gate: Gate, rule: Rule, gates: tuple[Gate, ...]) -> list[Evidence]:
    found: list[Evidence] = []
    for task in build.tasks:
        instruction, reason = split_skip(task.text)
        if leading_gates(instruction, gates).get(gate.id) != rule:
            continue
        if task.checked:
            found.append(_task_evidence(build, task, DONE, "checked task"))
        elif reason:
            found.append(_task_evidence(build, task, SKIPPED, "skipped task"))
        else:
            found.append(_task_evidence(build, task, OPEN, "unchecked task"))
    return found


def _branch_covers(build: Build, names: list[str]) -> tuple[str, ...]:
    if build.final_branch in names:
        return (WHOLE_BUILD,)
    return tuple(p for p in build.partitions if p in names or p.removeprefix("feat/") in names)


def _heading_branches(review: str) -> list[str]:
    """The branches named in the first `## Code Review:` heading of review.md."""
    headings: list[str] = re.findall(r"^## Code Review:(.*)$", review, re.MULTILINE)
    return [n.strip(" `\r") for n in re.split(r",|\band\b", re.sub(r"\([^)]*\)", "", headings[0]))] if headings else []


def _resolve_verdict(build: Build, gate: Gate, rule: Rule, gates: tuple[Gate, ...]) -> list[Evidence]:
    records: list[dict] = read_lines(build.folder / CHECKS_FILE)
    latest: dict[tuple[str, str], dict] = latest_verdicts(records)
    reviewed: list[str] = [branch for branch, kind in latest if kind == "code"]
    if reviewed:  # the records decide; review.md can only say which partitions an old, branchless record covered
        covered: tuple[str, ...] = _branch_covers(build, reviewed)
        if "" in reviewed and build.kind != "initiative":  # a fix or tweak has one branch
            covered = (build.final_branch,)
        elif not covered and build.review is not None:
            covered = _branch_covers(build, _heading_branches(build.review))
        standing: list[dict] = blocking_reviews(records, build.final_branch, build.folder)
        blocked: list[str] = [str(r.get("branch") or "") for r in standing if r.get("kind") == "code"]
        if blocked:
            where: str = ", ".join(b for b in blocked if b) or "an unrecorded branch"
            covers: tuple[str, ...] = _branch_covers(build, blocked)
            return [Evidence(OPEN, f"code review record: BLOCK on {where}", CHECKS_FILE, covers, decisive=True, started=True)]
        return [Evidence(DONE, "code review record", CHECKS_FILE, covered, started=True)]
    if build.review is None:
        return []
    verdicts: list[str] = [v for line in build.review.splitlines() if (v := parse_verdict(line))]
    covers: tuple[str, ...] = ()
    names: list[str] = _heading_branches(build.review)
    covers = _branch_covers(build, names)
    scope: str = f" for {', '.join(n for n in names if n)}" if names else ""
    if "BLOCK" in verdicts:
        return [Evidence(OPEN, f"review.md: BLOCK{scope}", "review.md", covers, decisive=True, started=True)]
    if not verdicts:
        return [Evidence(OPEN, "review.md has no readable verdict", "review.md", covers, started=True)]
    return [Evidence(DONE, f"review.md: {verdicts[0]}{scope}", "review.md", covers, started=True)]


def _resolve_canon_commit(build: Build, gate: Gate, rule: Rule, gates: tuple[Gate, ...]) -> list[Evidence]:
    found: list[Evidence] = []
    significance: list[Task] = [t for t in build.tasks if build.kind != "initiative" and "significance check" in t.text.lower()]
    skipped: bool = False
    for task in significance:
        if not task.checked and split_skip(task.text)[1]:
            skipped = True
            found.append(_task_evidence(build, task, SKIPPED, "skipped task"))
        else:
            quoted: Evidence = _task_evidence(build, task, NO_RECORD, "context only")
            found.append(Evidence(NO_RECORD, quoted.text, quoted.source, context=True, line=task.line))
    if build.location != "archive" or not build.git.available:
        return found
    sha: str | None = build.git.archive_commit
    if sha:
        if build.git.canon_files and not build.git.other_archives_added:
            count: int = len(build.git.canon_files)
            found.append(
                Evidence(
                    DONE,
                    f"changed {count} canon document{'s' if count != 1 else ''}",
                    f"commit {sha[:7]}",
                    (WHOLE_BUILD,),
                    decisive=True,
                    started=True,
                )
            )
        return found
    checked: bool = any(t.checked and leading_gates(split_skip(t.text)[0], gates).get(gate.id) for t in build.tasks)
    if not checked and not skipped:
        found.append(Evidence(OPEN, "the archive folder is not committed yet", "git", (WHOLE_BUILD,), pending=True))
    return found


def _final_pr(build: Build) -> Evidence:
    """The first matching row of the final PR table."""
    git: GitFacts = build.git

    def result(
        state: str, text: str, source: str = "git", merge: Merge | None = None, started: bool = False, pending: bool = False, line: int | None = None
    ) -> Evidence:
        url: str | None = None
        if merge:
            number: re.Match[str] | None = _pr_subject(build.final_branch).match(merge.subject)
            if number and git.web_url:
                url = f"{git.web_url}/pull/{number.group(1)}"
        return Evidence(state, text, source, (WHOLE_BUILD,), decisive=True, started=started, pending=pending, url=url, line=line)

    disabled: Evidence = result(SKIPPED, "lifecycle.json: no PR at initiatives", "lifecycle.json")
    if not git.available:
        return disabled if build.pr_on_initiatives is False else result(NO_RECORD, "git evidence is unavailable")

    archived: bool = build.location == "archive"
    pattern: re.Pattern[str] = _pr_subject(build.final_branch)
    subjects: list[Merge] = [m for m in git.merges if pattern.match(m.subject)]
    after_kickoff: list[Merge] = [m for m in subjects if build.kickoff and m.time >= build.kickoff]

    def merged(merge: Merge) -> Evidence:
        number: str = pattern.match(merge.subject).group(1)
        return result(DONE, f"merged PR #{number}", f"commit {merge.sha[:7]}", merge, started=True)

    if archived:
        for merge in subjects:
            if merge.on_default and merge.brought_archive:
                return merged(merge)
        for merge in after_kickoff:
            if merge.on_default and git.on_default and build.archived_at and merge.time <= build.archived_at:
                return merged(merge)

    open_pr: list[Task] = [t for t in build.tasks if t.text.replace("**", "").startswith("Open PR")]
    ours: re.Pattern[str] = re.compile(rf"Open PR:\s*`?{re.escape(build.final_branch)}(?![\w./-])")
    if archived and git.on_default:
        for task in open_pr:
            if task.checked and ours.match(task.text.replace("**", "")):
                return result(
                    DONE, f"checked task: {_ID_COMMENT_RE.sub('', task.text).strip()}", f"{build.spec_file}:{task.line}", started=True, line=task.line
                )
    if build.pr_on_initiatives is False:
        return disabled
    if archived and git.on_default:
        return result(NO_RECORD, f"On {git.default_branch}, but no PR is recorded")

    opened: bool = any(
        e.get("type") == "pr.opened" and build.final_branch in (e.get("branch"), _dict(e.get("data")).get("head")) for e in build.events
    )
    merged_live: Merge | None = None if archived else next(iter(after_kickoff), None)
    pending: bool = archived
    if merged_live:
        return result(OPEN, "a PR was merged; the build is not archived", f"commit {merged_live.sha[:7]}", merged_live, started=True)
    if opened:
        return result(OPEN, "pr.opened event", "events.jsonl", started=True, pending=pending)
    if open_pr:
        task: Task = next((t for t in open_pr if ours.match(t.text.replace("**", ""))), open_pr[-1])
        return result(
            OPEN,
            f"task: {_ID_COMMENT_RE.sub('', task.text).strip()}",
            f"{build.spec_file}:{task.line}",
            started=task.checked and bool(ours.match(task.text.replace("**", ""))),
            pending=pending,
            line=task.line,
        )
    if archived:
        return result(OPEN, f"the archive folder is not on {git.default_branch}", pending=pending)
    return result(NO_RECORD, "no PR is recorded")


def _resolve_final_pr(build: Build, gate: Gate, rule: Rule, gates: tuple[Gate, ...]) -> list[Evidence]:
    return [_final_pr(build)]


RESOLVERS: dict = {
    "task": _resolve_task,
    "verdict": _resolve_verdict,
    "canon_commit": _resolve_canon_commit,
    "final_pr": _resolve_final_pr,
}


def combine(build: Build, gate: Gate, evidence: list[Evidence]) -> Result:
    """One state per gate; the first rule that fits applies."""
    counted: list[Evidence] = [e for e in evidence if not e.context]

    def result(state: str, extra: tuple[Evidence, ...] = ()) -> Result:
        return Result(gate.label, state, (*extra, *evidence), gate.id)

    decisive: list[Evidence] = [e for e in counted if e.decisive]
    if decisive:
        return Result(gate.label, decisive[0].state, (*decisive, *(e for e in evidence if e not in decisive)), gate.id)
    if not counted:
        return result(NO_RECORD)
    unchecked: list[Evidence] = [e for e in counted if e.state == OPEN]
    if unchecked:
        return Result(gate.label, OPEN, (*unchecked, *(e for e in evidence if e not in unchecked)), gate.id)
    if gate.per_partition:
        covered: set[str] = {name for e in counted for name in e.covers}
        missing: list[str] = [p for p in (build.partitions or (UNIT,)) if p not in covered and WHOLE_BUILD not in covered]
        if missing:
            names: str = ", ".join(p for p in missing if p) or "this build"
            return result(OPEN, (Evidence(OPEN, f"no clear record for {names}", "coverage"),))
    skipped: list[Evidence] = [e for e in counted if e.state == SKIPPED]
    if skipped:
        return Result(gate.label, SKIPPED, (*skipped, *(e for e in evidence if e not in skipped)), gate.id)
    return result(DONE)


def evaluate_gates(build: Build, gates: tuple[Gate, ...] = GATES) -> list[Result]:
    return [combine(build, gate, [e for rule in gate.rules for e in RESOLVERS[rule.kind](build, gate, rule, gates)]) for gate in gates]


# ── Stages ───────────────────────────────────────────────────────────────────


def partition_merge(build: Build, partition: str) -> Merge | None:
    """The merge of this partition that belongs to this build (dated within it)."""
    if not build.kickoff or (build.location == "archive" and not build.archived_at):
        return None
    name: str = re.escape(partition)
    target: str = re.escape(f"initiative/{build.name}")
    direct: re.Pattern[str] = re.compile(rf"^(?:Merge|merge:)\s+(?:branch\s+)?'?{name}'?(?:\s+\([^)]*\))?\s+into\s+'?{target}'?(?:\s|$)")
    pull: re.Pattern[str] = _pr_subject(partition)
    for merge in build.git.merges:
        if merge.time < build.kickoff or (build.archived_at and merge.time > build.archived_at):
            continue
        if direct.match(merge.subject) or pull.match(merge.subject):
            return merge
    return None


def _partition_stage(build: Build, partition: str) -> tuple[str, bool, list[Evidence]]:
    """(state or "", started, evidence) for one partition."""
    tasks: list[Task] = [t for t in build.tasks if build.kind != "initiative" or partition in _section_partitions(t.section)]
    checked: int = sum(t.checked for t in tasks)
    skipped: int = sum(not t.checked and split_skip(t.text)[1] is not None for t in tasks)
    evidence: list[Evidence] = [Evidence(NO_RECORD, f"{checked} of {len(tasks)} tasks checked", build.spec_file)]
    merge: Merge | None = partition_merge(build, partition)
    completed: bool = any(
        e.get("type") == "partition.complete" and partition in (e.get("branch"), _dict(e.get("data")).get("partition")) for e in build.events
    )
    started: bool = (
        bool(checked)
        or partition in build.registered_branches
        or any(e.get("type") == "branch.created" and partition in (e.get("branch"), _dict(e.get("data")).get("branch")) for e in build.events)
    )
    state: str = ""
    if merge:
        number: re.Match[str] | None = _pr_subject(partition).match(merge.subject)
        url: str | None = f"{build.git.web_url}/pull/{number.group(1)}" if number and build.git.web_url else None
        evidence.insert(0, Evidence(DONE, f"merged: {merge.subject}", f"commit {merge.sha[:7]}", url=url))
        state = DONE
    elif completed:
        evidence.insert(0, Evidence(DONE, "partition.complete event", "events.jsonl"))
        state = DONE
    elif tasks and checked + skipped == len(tasks):
        state = DONE if checked else SKIPPED
    return state, bool(started), evidence


def _kickoff_evidence(build: Build) -> Evidence:
    if not build.kickoff:
        return Evidence(DONE, "kicked off, date not recorded", f"folder in {build.location}")
    if any(e.get("type") == "initiative.kicked_off" for e in build.events):
        source: str = "events.jsonl"
    else:
        source = ".cicadas_metadata.json" if build.location == "archive" else "registry.json"
    return Evidence(DONE, f"kicked off, {build.kickoff:%Y-%m-%d}", source)


def evaluate_stages(build: Build, gates: list[Result]) -> list[Result]:
    by_id: dict[str, Result] = {g.id: g for g in gates}
    archived: bool = build.location == "archive"
    rows: list[tuple[str, str, str, bool, list[Evidence]]] = []  # id, label, state, started, evidence

    kicked: bool = build.location != "draft" or any(e.get("type") == "initiative.kicked_off" for e in build.events)
    in_drafts: str = "specs are in drafts/"
    rows.append(
        (
            "emergence",
            "Emergence",
            DONE if kicked else "",
            build.location == "draft",
            [Evidence(DONE if kicked else OPEN, "kickoff happened" if kicked else in_drafts, "folder")],
        )
    )
    rows.append(("kickoff", "Kickoff", DONE if kicked else "", False, [_kickoff_evidence(build)] if kicked else []))

    for partition in build.partitions:
        state, started, evidence = _partition_stage(build, partition)
        final: Result | None = by_id.get("final-pr")
        if build.kind != "initiative" and final and final.state == DONE:
            state = DONE
            evidence = [*final.evidence[:1], *evidence]
        rows.append(("partition", partition, state, started, evidence))

    if build.kind == "initiative":
        merged: int = sum(partition_merge(build, p) is not None for p in build.partitions)
        total: int = len(build.partitions)
        rows.append(
            (
                "merges",
                "Merges",
                DONE if total and merged == total else "",
                bool(merged),
                [Evidence(NO_RECORD, f"{merged} of {total} partitions have a merge commit", "git")],
            )
        )

    for gate_id, label in (("code-review", "Review"), ("canon", "Canon"), ("final-pr", "Final PR")):
        gate: Result | None = by_id.get(gate_id)
        if not gate:
            continue
        state = gate.state if gate.state in (DONE, SKIPPED) else ""
        started = any(e.started for e in gate.evidence) or (gate_id == "code-review" and build.review is not None)
        evidence = list(gate.evidence[:1])
        if archived:
            state = gate.state
            if gate_id == "final-pr" and gate.state == OPEN:
                state = CURRENT
        rows.append((gate_id, label, state, started, evidence))

    states: list[str] = [
        state or ((OPEN if started else NO_RECORD) if archived else (CURRENT if started else NOT_REACHED)) for _, _, state, started, _ in rows
    ]
    if not archived and CURRENT not in states:
        for i, state in enumerate(states):
            if state not in (DONE, SKIPPED):
                states[i] = CURRENT
                break
    return [Result(label, state, tuple(evidence), row_id) for (row_id, label, _, _, evidence), state in zip(rows, states, strict=True)]
