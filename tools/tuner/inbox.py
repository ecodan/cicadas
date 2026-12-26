# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The privacy gate and filing. The Cicadas repo is public: unsafe text is refused, never rewritten."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from collect import builds, git, pull_requests, read, record_files, transcripts_for

SHINGLE: int = 8
FIELDS: tuple[str, ...] = ("title", "problem", "evidence", "change", "saving")
KINDS: tuple[str, ...] = ("tokens", "checks", "technique")
STOPWORDS: frozenset[str] = frozenset({"that", "this", "with", "from", "into", "when", "should", "make", "more"})
URL: re.Pattern[str] = re.compile(r"https?://\S+")
EMAIL: re.Pattern[str] = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
ABSOLUTE: re.Pattern[str] = re.compile(r"(?<![\w.])(?:~/[\w.-]+(?:/[\w.-]+)*|(?:[A-Za-z]:)?[/\\](?:[\w.-]+[/\\])+[\w.-]*)")
RELATIVE: re.Pattern[str] = re.compile(r"(?<![\w./-])\.?[\w-]+(?:/[\w.-]+)+")
IDENTIFIER: re.Pattern[str] = re.compile(r"\b(?:[A-Za-z0-9]+_\w+|[a-z]+[A-Z]\w*|[A-Z][a-z0-9]+[A-Z]\w*|[A-Za-z_]\w+\.[A-Za-z_]\w+)\b|\b\w+\(\)")
TICKET: re.Pattern[str] = re.compile(r"\b[A-Z]{2,}-\d+\b")
OWN_PARTS: tuple[str, ...] = ("src/cicadas", "tools/tuner", "docs", "README.md")


class Refused(ValueError):
    pass


def main_checkout(checkout: Path) -> Path | None:
    common: str | None = git(checkout, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common.strip()).parent if common else None


def inside_git(path: Path) -> bool:
    probe: Path = path.resolve()
    while not probe.is_dir():
        probe = probe.parent
    return git(probe, "rev-parse", "--is-inside-work-tree") is not None


def in_a_project(path: Path) -> bool:
    """Inside a git work tree, or below a folder that holds Cicadas records."""
    resolved: Path = path.resolve()
    home: Path = Path.home().resolve()
    return inside_git(resolved) or any((p / ".cicadas").is_dir() for p in (resolved, *resolved.parents) if p != home)


def own_text(checkout: Path) -> str:
    """Cicadas's own public text: words and identifiers found here are not private."""
    tracked: list[str] = (git(checkout, "ls-files", "-z", *OWN_PARTS) or "").split("\0")
    return "\n".join(read(checkout / name, []) for name in tracked if name.endswith((".md", ".py", ".json")))


def vocabulary(checkout: Path) -> set[str]:
    """Command and document names, the only build or branch names that may appear."""
    registry: str = read(checkout / "src" / "cicadas" / "scripts" / "command_registry.py", [])
    out: set[str] = set(re.findall(r'CommandSpec\("([\w-]+)"', registry))
    for folder in ("templates", "emergence", "rubrics"):
        out |= {p.stem for p in (checkout / "src" / "cicadas" / folder).glob("*.md")}
    return out


def words_of(text: str) -> set[str]:
    """Lower-cased words, with camelCase split and a plural s dropped, so near forms match."""
    spread: str = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text) + " " + text
    found: set[str] = set(re.findall(r"[^\W\d_][^\W_]{2,}", spread.lower()))  # any alphabet
    return {w[:-1] if w.endswith("s") and len(w) > 3 else w for w in found}


def is_checkout(project: Path, checkout: Path) -> bool:
    home: Path | None = main_checkout(checkout)
    return home is not None and main_checkout(project) == home


def identity_of(project: Path, level: int) -> set[str]:
    """Folder, git identity and remote parts; history authors too from level 2."""
    out: set[str] = {project.name}
    out |= {v.strip() for k in ("user.name", "user.email") if (v := git(project, "config", k))}
    for url in re.findall(r"^\S+\s+(\S+)", git(project, "remote", "-v") or "", flags=re.M):
        out |= {part for part in re.split(r"[/:@]", re.sub(r"\.git$", "", url)) if part not in ("", "https", "http", "ssh", "git")}
    if level >= 2:
        out |= set((git(project, "log", "--all", "--format=%an%n%ae") or "").splitlines())
    return out


def private_names(projects: list[Path], level: int, checkout: Path) -> set[str]:
    identity: set[str] = set()
    work: set[str] = set()
    for project in projects:
        if not is_checkout(project, checkout):
            identity |= identity_of(project, level)
        work |= {b["name"] for b in builds(project)}
        registry: str = read(project / ".cicadas" / "registry.json", []) if (project / ".cicadas" / "registry.json").exists() else "{}"
        data: dict = json.loads(registry or "{}")
        work |= set(data.get("initiatives", {}))
        work |= {part for branch in data.get("branches", {}) for part in (branch, branch.split("/", 1)[-1])}
    public: set[str] = {"github.com", "gitlab.com", "bitbucket.org", "origin", "upstream"}
    return {n for n in identity - public if len(n) > 1} | {n for n in work - vocabulary(checkout) if len(n) > 2}


def shingles(text: str) -> set[str]:
    tokens: list[str] = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(tokens[i : i + SHINGLE]) for i in range(len(tokens) - SHINGLE + 1)}


def material(projects: list[Path], level: int, transcripts: Path | None) -> list[str]:
    """Every text the reviewing agent could have read at this level; refuses if part of it cannot be read."""
    not_read: list[str] = []
    out: list[str] = []
    for project in projects:
        out += [read(path, not_read) for path in record_files(project)]
        out += [str(path.relative_to(project)) for path in record_files(project)]
        if level >= 2 and git(project, "rev-parse", "--git-dir") is not None:
            log: str | None = git(project, "log", "--all", "--format=%B")
            if log is None:
                not_read.append(f"{project}: git history")
            out.append(log or "")
            if git(project, "remote"):
                pulls: list[dict] | None = pull_requests(project, not_read)
                for pull in pulls or []:
                    replies: list[dict] = pull.get("comments", []) + pull.get("reviews", [])
                    out += [str(pull.get("body", ""))] + [str(c.get("body", "")) for c in replies]
    if level == 3 and transcripts:
        matched: list[tuple[Path, str]] = list(transcripts_for(projects, transcripts, not_read))
        if not matched:
            raise Refused("no transcript mentions these projects, so their text cannot be checked; use a lower level")
        out += [s for _, text in matched for s in _transcript_strings(text)]
    if not_read:
        raise Refused("cannot check against records that cannot be read (a lower level may avoid them): " + "; ".join(not_read))
    return out


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    items: list = list(value.values()) if isinstance(value, dict) else value if isinstance(value, list) else []
    return [s for item in items for s in _strings(item)]


def _transcript_strings(text: str) -> list[str]:
    """Strings of a transcript in any layout; the raw text of whatever is not JSON."""
    try:
        return _strings(json.loads(text))
    except json.JSONDecodeError:
        pass
    out: list[str] = []
    for line in text.splitlines():
        try:
            out += _strings(json.loads(line))
        except json.JSONDecodeError:
            out.append(line)
    return out


def text_problems(text: str, names: set[str], own: str, checkout: Path, allowed: set[str]) -> list[str]:
    found: list[str] = [f"private name '{n}'" for n in sorted(names) if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text, re.I)]
    found += [f"email address '{m}'" for m in EMAIL.findall(text)]
    for ticket in TICKET.findall(text):  # ADR-2 and UTF-8 look like tickets; a prefix Cicadas uses is not one
        if ticket.lower() not in allowed and ticket.rsplit("-", 1)[0] + "-" not in own:
            found.append(f"ticket number '{ticket}'")
    if "`" in text or "~~~" in text:
        found.append("inline code or a code fence")
    bare: str = EMAIL.sub(" ", URL.sub(" ", text))
    found += [f"absolute path '{m}'" for m in ABSOLUTE.findall(bare)]
    for match in RELATIVE.findall(bare):
        looks_like_path: bool = "." in match.rsplit("/", 1)[-1].rstrip(".") or match.count("/") > 1
        if looks_like_path and match.rstrip(".") not in own and not (checkout / match.rstrip(".")).exists():
            found.append(f"path '{match}'")
    found += [f"identifier '{m}' is not in Cicadas" for m in IDENTIFIER.findall(bare) if m not in own and m.lower() not in allowed]
    return found


def _context(facts: dict[str, Any]) -> tuple[list[Path], int, Path | None]:
    """Only the paths and level are taken from the facts file; everything else is read again."""
    projects: list[Path] = [Path(p) for p in facts.get("projects", [])]
    transcripts: Path | None = Path(facts["transcripts"]) if facts.get("transcripts") else None
    missing: list[Path] = [p for p in projects + ([transcripts] if transcripts else []) if not p.is_dir()]
    if not projects or missing:
        raise Refused(f"the facts file names folders that are no longer there: {', '.join(map(str, missing)) or 'none named'}")
    return projects, int(facts.get("level", 1)), transcripts


class Gate:
    """Everything that decides whether a piece of text may leave, built from the facts file."""

    def __init__(self, facts: dict[str, Any], checkout: Path, allow: list[str]) -> None:
        projects, level, transcripts = _context(facts)
        self.checkout: Path = checkout
        self.own: str = own_text(checkout)
        own_words: set[str] = words_of(self.own)
        allowed: set[str] = words_of(" ".join(allow))
        self.allowed: set[str] = {a.lower() for a in allow}
        self.names: set[str] = {
            n for n in private_names(projects, level, checkout) if n.lower() not in self.allowed and not (words_of(n) and words_of(n) <= allowed)
        }
        texts: list[str] = material(projects, level, transcripts)
        self.copied: set[str] = shingles("\n".join(texts)) - shingles(self.own)
        outside: list[Path] = [p for p in projects if not is_checkout(p, checkout)]
        theirs: list[str] = material(outside, level, transcripts) if outside else []
        theirs += [value for project in outside for value in identity_of(project, level)]
        self.words: set[str] = words_of("\n".join(theirs)) - own_words - allowed

    def problems(self, text: str) -> list[str]:
        found: list[str] = text_problems(text, self.names, self.own, self.checkout, self.allowed)
        private: list[str] = sorted(words_of(text) & self.words)
        if private:
            found.append(f"words from the project that Cicadas never uses: {', '.join(private)}")
        copied: set[str] = shingles(text) & self.copied
        if copied:
            found.append(f"copied from project records: '{sorted(copied)[0]}'")
        return found


def query_problems(query: str, facts: dict[str, Any], checkout: Path, allow: list[str] | None = None) -> list[str]:
    return Gate(facts, checkout, allow or []).problems(query)


def title_words(title: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", title.lower()) if len(w) > 3 and w not in STOPWORDS}


def known_titles(home: Path) -> list[str]:
    files: list[Path] = [home / ".cicadas" / "punchlist.md", *sorted((home / ".cicadas" / "inbox").glob("*.md"))]
    return [t for f in files if f.exists() for t in re.findall(r"^### (?:\d+\. )?(.+)$", read(f, []), flags=re.M)]


def duplicate_of(title: str, known: list[str]) -> str | None:
    mine: set[str] = title_words(title)
    for other in known:
        theirs: set[str] = title_words(other)
        if mine and theirs and len(mine & theirs) * 2 >= min(len(mine), len(theirs)):
            return other
    return None


def _validated(data: object) -> tuple[list[str], list[dict]]:
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list) or not isinstance(data.get("queries"), list):
        raise Refused('the findings file needs "queries" and "findings" lists')
    for number, finding in enumerate(data["findings"], 1):
        missing: list[str] = [f for f in FIELDS if not isinstance(finding.get(f), str) or not finding[f].strip()]
        if missing or finding.get("kind") not in KINDS:
            raise Refused(f"finding {number} needs {', '.join(missing) or 'a kind: ' + ', '.join(KINDS)}")
        if finding["kind"] == "technique" and not str(finding.get("source", "")).startswith("http"):
            raise Refused(f"finding {number} is a technique and needs a source link")
    return [str(q) for q in data["queries"]], data["findings"]


def submit(facts_file: Path, findings_file: Path, report_file: Path, checkout: Path, allow: list[str] | None = None) -> Path:
    """Check the report and findings, then write one file to the inbox. Returns its path."""
    home: Path | None = main_checkout(checkout)
    for path in (facts_file, findings_file, report_file):
        if in_a_project(path):
            raise Refused(f"{path} is inside a git work tree or a project; keep drafts and facts outside")
    facts: dict = json.loads(facts_file.read_text(encoding="utf-8"))
    projects, level, _ = _context(facts)
    queries, findings = _validated(json.loads(findings_file.read_text(encoding="utf-8")))
    report: str = report_file.read_text(encoding="utf-8")
    gate: Gate = Gate(facts, checkout, allow or [])
    parts: list[tuple[str, str]] = [("report", report)] + [(f"query {i}", q) for i, q in enumerate(queries, 1)]
    parts += [(f"finding {i} {k}", str(v)) for i, f in enumerate(findings, 1) for k, v in f.items()]
    problems: list[str] = []
    for where, text in parts:
        problems += [f"{where}: {p}" for p in gate.problems(text)]
    if problems:
        raise Refused("nothing written.\n  " + "\n  ".join(problems))
    known: list[str] = known_titles(home) if home else []
    now: datetime = datetime.now(UTC)
    out: list[str] = [
        f"# Cicadas tuner, {now:%Y-%m-%d}",
        "",
        f"Record level {level}, {len(projects)} project(s).",
        *([f"Words approved by the maintainer: {', '.join(allow)}"] if allow else []),
        "",
        report.strip(),
        "",
        "## Findings, most important first",
        "",
    ]
    for finding in findings:
        out += [f"### {finding['title']}", ""]
        if duplicate := duplicate_of(finding["title"], known):
            out += [f"Possible duplicate of: {duplicate}", ""]
        out += [f"- **{k.title()}:** {finding[k]}" for k in (*FIELDS[1:], "kind", "source") if finding.get(k)] + [""]
    if queries:
        out += ["## Searches run", ""] + [f"- {q}" for q in queries] + [""]
    folder: Path = home / ".cicadas" / "inbox" if home else findings_file.resolve().parent
    folder.mkdir(parents=True, exist_ok=True)
    if home:
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")
    target: Path = folder / f"{now:%Y%m%d-%H%M%S}-cicadas-tuner.md"
    number: int = 2
    while target.exists():
        target = folder / f"{now:%Y%m%d-%H%M%S}-{number}-cicadas-tuner.md"
        number += 1
    target.write_text("\n".join(out), encoding="utf-8")
    return target
