# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The privacy gate and filing. The Cicadas repo is public: unsafe text is refused, never rewritten."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from collect import builds, git, json_lines, pull_requests, read, record_files, transcripts_for

SHINGLE: int = 8
FIELDS: tuple[str, ...] = ("title", "problem", "evidence", "change", "saving")
KINDS: tuple[str, ...] = ("tokens", "checks", "technique")
STOPWORDS: frozenset[str] = frozenset({"that", "this", "with", "from", "into", "when", "should", "make", "more"})
URL: re.Pattern[str] = re.compile(r"https?://\S+")
EMAIL: re.Pattern[str] = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
ABSOLUTE: re.Pattern[str] = re.compile(r"(?<![\w.])(?:~|[A-Za-z]:)?[/\\](?:[\w.-]+[/\\])+[\w.-]*")
RELATIVE: re.Pattern[str] = re.compile(r"(?<![\w./-])\.?[\w-]+(?:/[\w.-]+)+")
IDENTIFIER: re.Pattern[str] = re.compile(r"\b(?:[A-Za-z0-9]+_\w+|[a-z]+[A-Z]\w*|[A-Za-z_]\w+\.[A-Za-z_]\w+)\b")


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


def own_text(checkout: Path) -> str:
    """Cicadas's own shipped text: words and identifiers found here are not private."""
    tracked: list[str] = (git(checkout, "ls-files", "-z", "src/cicadas") or "").split("\0")
    return "\n".join(read(checkout / name, []) for name in tracked if name.endswith((".md", ".py", ".json")))


def vocabulary(checkout: Path) -> set[str]:
    """Command and document names, the only build or branch names that may appear."""
    registry: str = read(checkout / "src" / "cicadas" / "scripts" / "command_registry.py", [])
    out: set[str] = set(re.findall(r'CommandSpec\("([\w-]+)"', registry))
    for folder in ("templates", "emergence", "rubrics"):
        out |= {p.stem for p in (checkout / "src" / "cicadas" / folder).glob("*.md")}
    return out


def private_names(projects: list[Path], level: int, checkout: Path) -> set[str]:
    identity: set[str] = set()
    work: set[str] = set()
    home: Path | None = main_checkout(checkout)
    for project in projects:
        if home is None or main_checkout(project) != home:
            identity.add(project.name)
            identity |= {v.strip() for k in ("user.name", "user.email") if (v := git(project, "config", k))}
            for url in (
                re.findall(r"url\s*=\s*(\S+)", git(project, "config", "--local", "--list") or "") + (git(project, "remote", "-v") or "").split()
            ):
                identity |= set(re.sub(r"\.git$", "", url).split(":")[-1].split("/")[-2:]) if "/" in url else set()
        if level >= 2:
            identity |= set((git(project, "log", "--all", "--format=%an%n%ae") or "").splitlines())
        work |= {b["name"] for b in builds(project)}
        registry: str = read(project / ".cicadas" / "registry.json", []) if (project / ".cicadas" / "registry.json").exists() else "{}"
        data: dict = json.loads(registry or "{}")
        work |= set(data.get("initiatives", {}))
        work |= {part for branch in data.get("branches", {}) for part in (branch, branch.split("/", 1)[-1])}
    return {n for n in identity if len(n) > 2} | {n for n in work - vocabulary(checkout) if len(n) > 2}


def shingles(text: str) -> set[str]:
    tokens: list[str] = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(tokens[i : i + SHINGLE]) for i in range(len(tokens) - SHINGLE + 1)}


def corpus(projects: list[Path], level: int, transcripts: Path | None) -> set[str]:
    """Every eight-word run in the material the reviewing agent could have read at this level."""
    not_read: list[str] = []
    out: set[str] = set()
    for project in projects:
        for path in record_files(project):
            out |= shingles(read(path, not_read))
        if level >= 2:
            out |= shingles(git(project, "log", "--all", "--format=%B") or "")
            for pull in pull_requests(project, []) or []:
                out |= shingles(
                    "\n".join([str(pull.get("body", ""))] + [str(c.get("body", "")) for c in pull.get("comments", []) + pull.get("reviews", [])])
                )
    if level == 3 and transcripts:
        for _, text in transcripts_for(projects, transcripts, not_read):
            for line in json_lines(text):
                out |= shingles("\n".join(_strings(line)))
    if not_read:
        raise Refused("cannot check against records that cannot be read: " + "; ".join(not_read))
    return out


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    items: list = list(value.values()) if isinstance(value, dict) else value if isinstance(value, list) else []
    return [s for item in items for s in _strings(item)]


def text_problems(text: str, names: set[str], own: str, checkout: Path) -> list[str]:
    found: list[str] = [f"private name '{n}'" for n in sorted(names) if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text, re.I)]
    found += [f"email address '{m}'" for m in EMAIL.findall(text)]
    if "`" in text or "~~~" in text:
        found.append("inline code or a code fence")
    bare: str = EMAIL.sub(" ", URL.sub(" ", text))
    found += [f"absolute path '{m}'" for m in ABSOLUTE.findall(bare)]
    for match in RELATIVE.findall(bare):
        looks_like_path: bool = "." in match.rsplit("/", 1)[-1].rstrip(".") or match.count("/") > 1
        if looks_like_path and match.rstrip(".") not in own and not (checkout / match.rstrip(".")).exists():
            found.append(f"path '{match}'")
    found += [f"identifier '{m}' is not in Cicadas" for m in IDENTIFIER.findall(bare) if m not in own]
    return found


def _context(facts: dict[str, Any]) -> tuple[list[Path], int, Path | None]:
    """Only the paths and level are taken from the facts file; everything else is read again."""
    projects: list[Path] = [Path(p) for p in facts.get("projects", [])]
    transcripts: Path | None = Path(facts["transcripts"]) if facts.get("transcripts") else None
    missing: list[Path] = [p for p in projects + ([transcripts] if transcripts else []) if not p.is_dir()]
    if not projects or missing:
        raise Refused(f"the facts file names folders that are no longer there: {', '.join(map(str, missing)) or 'none named'}")
    return projects, int(facts.get("level", 1)), transcripts


def query_problems(query: str, facts: dict[str, Any], checkout: Path) -> list[str]:
    projects, level, _ = _context(facts)
    return text_problems(query, private_names(projects, level, checkout), own_text(checkout), checkout)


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


def submit(facts_file: Path, findings_file: Path, report_file: Path, checkout: Path) -> Path:
    """Check the report and findings, then write one file to the inbox. Returns its path."""
    home: Path | None = main_checkout(checkout)
    for path in (facts_file, findings_file, report_file):
        if inside_git(path):
            raise Refused(f"{path} is inside a git work tree; keep drafts and facts outside")
    facts: dict = json.loads(facts_file.read_text(encoding="utf-8"))
    projects, level, transcripts = _context(facts)
    queries, findings = _validated(json.loads(findings_file.read_text(encoding="utf-8")))
    report: str = report_file.read_text(encoding="utf-8")
    names: set[str] = private_names(projects, level, checkout)
    own: str = own_text(checkout)
    private: set[str] = corpus(projects, level, transcripts) - shingles(own)
    parts: list[tuple[str, str]] = [("report", report)] + [(f"query {i}", q) for i, q in enumerate(queries, 1)]
    parts += [(f"finding {i} {k}", str(v)) for i, f in enumerate(findings, 1) for k, v in f.items()]
    problems: list[str] = []
    for where, text in parts:
        problems += [f"{where}: {p}" for p in text_problems(text, names, own, checkout)]
        copied: set[str] = shingles(text) & private
        if copied:
            problems.append(f"{where}: copied from project records: '{sorted(copied)[0]}'")
    if problems:
        raise Refused("nothing written.\n  " + "\n  ".join(problems))
    known: list[str] = known_titles(home) if home else []
    now: datetime = datetime.now(UTC)
    out: list[str] = [
        f"# Cicadas tuner, {now:%Y-%m-%d}",
        "",
        f"Record level {level}, {len(projects)} project(s).",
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
