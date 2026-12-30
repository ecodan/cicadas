# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Read a project's Cicadas records and count what can be counted. Read-only."""

from __future__ import annotations

import json
import re
import statistics
import subprocess
from collections import Counter
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

PRODUCT_ORDER: tuple[str, ...] = ("prd.md", "technical-brief.md", "ux.md", "operator-experience.md", "tech-design.md", "approach.md", "tasks.md")
SPEC_DOCS: tuple[str, ...] = PRODUCT_ORDER + ("tweaklet.md", "buglet.md")
OTHER_DOCS: tuple[str, ...] = ("requirements.md", "decisions.md", "consistency-findings.md", "review.md")
TEXT_SUFFIXES: frozenset[str] = frozenset({".md", ".json", ".jsonl", ".txt", ".yaml", ".yml", ".toml"})
ENOUGH: int = 5
REPEAT_WORDS: int = 12


def git(repo: Path, *args: str) -> str | None:
    try:
        done: subprocess.CompletedProcess[str] = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout


def words(text: str) -> int:
    return len(text.split())


def read(path: Path, not_read: list[str]) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        not_read.append(f"{path}: {type(error).__name__}")
        return ""


def json_lines(text: str) -> Iterator[dict]:
    for line in text.splitlines():
        try:
            item: object = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            yield item


def as_dict(text: str) -> dict:
    try:
        value: object = json.loads(text or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def builds(project: Path, since: date | None = None) -> list[dict[str, Any]]:
    state: Path = project / ".cicadas"
    if not state.is_dir():
        raise ValueError(f"{project} has no .cicadas folder")
    found: list[dict[str, Any]] = []
    for location in ("drafts", "active", "archive"):
        for folder in sorted((state / location).glob("*")):
            stamp: re.Match[str] | None = re.match(r"(\d{8})-", folder.name)
            old: bool = bool(since and stamp and stamp.group(1) < f"{since:%Y%m%d}")  # undated folders are current work
            if folder.is_dir() and not old:
                found.append({"name": re.sub(r"^\d{8}-?\d{6}-", "", folder.name), "location": location, "folder": folder})
    return found


def record_files(project: Path) -> list[Path]:
    return sorted(p for p in (project / ".cicadas").rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES)


def sections(text: str) -> list[str]:
    body: str = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    return [m.strip() for m in re.findall(r"^## (.+)$", body, flags=re.M) if m.strip() != "Progress"]


def slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")


def repeated_in(docs: dict[str, str]) -> list[dict[str, Any]]:
    """Words of paragraphs that appear in two documents of one build."""
    paragraphs: dict[str, set[str]] = {
        name: {" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if words(p) >= REPEAT_WORDS and not p.lstrip().startswith("---")}
        for name, text in docs.items()
    }
    names: list[str] = list(docs)
    out: list[dict[str, Any]] = []
    for i, first in enumerate(names):
        for second in names[i + 1 :]:
            shared: int = sum(words(p) for p in paragraphs[first] & paragraphs[second])
            if shared:
                out.append({"documents": [first, second], "words": shared})
    return out


def spellings(project: Path) -> set[str]:
    """The ways a transcript may write the path of a project or of one of its worktrees."""
    listed: str = git(project, "worktree", "list", "--porcelain") or ""
    home: str = str(Path.home())
    out: set[str] = set()
    top: str = (git(project, "rev-parse", "--show-toplevel") or "").strip()
    inside: Path = project.relative_to(top) if top and project.is_relative_to(top) else Path()
    # A project in a subfolder matches that subfolder in each worktree, never its neighbours.
    for full in {str(project), *(str(Path(tree) / inside) for tree in re.findall(r"^worktree (.+)$", listed, flags=re.M))}:
        out |= {full, full.removeprefix("/private")}
        if full.startswith(home + "/"):
            out.add("~" + full[len(home) :])
    return out


def transcripts_for(projects: list[Path], folder: Path, not_read: list[str]) -> Iterator[tuple[Path, str]]:
    """Transcript files that mention one of the projects; others are left alone."""
    if not folder.is_dir():
        raise ValueError(f"transcripts folder {folder} does not exist")
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix in (".jsonl", ".json"):
            text: str = read(path, not_read)
            if any(spelling in text for project in projects for spelling in spellings(project)):
                yield path, text


def _usages(value: object, owner: str | None = None) -> Iterator[tuple[str | None, dict]]:
    if isinstance(value, dict):
        ident: str | None = value["id"] if isinstance(value.get("id"), str) else owner
        if isinstance(value.get("usage"), dict):
            yield ident, value["usage"]
        for item in value.values():
            yield from _usages(item, ident)
    elif isinstance(value, list):
        for item in value:
            yield from _usages(item, owner)


def token_totals(projects: list[Path], folder: Path, not_read: list[str], since: date | None = None) -> dict[str, int] | None:
    """Summed usage records, once per message id; None when there are none (never zero)."""
    keys: dict[str, tuple[str, ...]] = {
        "input": ("input_tokens", "prompt_tokens"),
        "output": ("output_tokens", "completion_tokens"),
        "cache_read": ("cache_read_input_tokens",),
        "cache_creation": ("cache_creation_input_tokens",),
    }
    seen: dict[str, dict[str, int]] = {}
    for path, text in transcripts_for(projects, folder, not_read):
        for number, line in enumerate(json_lines(text)):
            stamp: object = line.get("timestamp")
            if since and not (isinstance(stamp, str) and stamp[:10] >= since.isoformat()):  # undated: cannot be placed
                continue
            for ident, usage in _usages(line):
                counts: dict[str, int] = {k: next((usage[n] for n in names if isinstance(usage.get(n), int)), 0) for k, names in keys.items()}
                if counts["input"] or counts["output"]:
                    seen[ident or f"{path}:{number}"] = counts
    if not seen:
        return None
    return {**{k: sum(c[k] for c in seen.values()) for k in keys}, "messages": len(seen)}


def history(project: Path, not_read: list[str], since: date | None = None) -> dict[str, Any]:
    window: list[str] = [f"--since-as-filter={since.isoformat()}T00:00:00"] if since else []
    log: str | None = git(project, "log", "--all", *window, "--name-only", "--format=%x00")
    if log is None:
        not_read.append(f"{project}: git history")
        return {"commits": 0, "records_only": 0, "pr_comments": None}
    commits: list[list[str]] = [[f for f in chunk.split("\n") if f] for chunk in log.split("\x00")[1:]]
    pulls: list[dict] | None = pull_requests(project, not_read)
    if pulls is not None and since:
        pulls = [p for p in pulls if str(p.get("createdAt", "9"))[:10] >= since.isoformat()]
    return {
        "commits": len(commits),
        "records_only": sum(1 for files in commits if files and all(f.startswith(".cicadas/") for f in files)),
        "pr_comments": None if pulls is None else sum(len(p.get("comments", [])) + len(p.get("reviews", [])) for p in pulls),
    }


def pull_requests(project: Path, not_read: list[str]) -> list[dict] | None:
    try:
        done: subprocess.CompletedProcess[str] = subprocess.run(
            ["gh", "pr", "list", "--state", "all", "--limit", "100", "--json", "number,createdAt,comments,reviews"],
            cwd=project,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        return json.loads(done.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        not_read.append(f"{project}: pull requests")
        return None


class Checks:
    """Runs of each check: how many stopped the work, and how many only had something to say."""

    def __init__(self) -> None:
        self.rows: dict[str, list[int]] = {}

    def add(self, name: str, blocked: bool, remarked: bool = False, cost: int = 0) -> None:
        row: list[int] = self.rows.setdefault(name, [0, 0, 0, 0])
        row[0] += 1
        row[1] += int(blocked)
        row[2] += int(remarked and not blocked)
        row[3] += cost

    def as_dict(self) -> dict[str, dict[str, Any]]:
        return {n: {"runs": r, "blocked": b, "remarked": m, "cost_words": w, "enough": r >= ENOUGH} for n, (r, b, m, w) in sorted(self.rows.items())}


def _checks_of(folder: Path, checks: Checks, not_read: list[str]) -> list[dict]:
    """Count one build's checks and round-trips; returns its check records."""
    records: list[dict] = list(json_lines(read(folder / "checks.jsonl", not_read))) if (folder / "checks.jsonl").exists() else []
    spec_blocks: int = 0
    for record in records:
        kind: str = str(record.get("type"))
        if kind in ("tests", "qa"):
            checks.add(kind, record.get("exit_code") != 0, cost=words(json.dumps(record)))
        elif kind == "review":
            found: str = str(record.get("findings") or "")
            verdict: object = record.get("verdict")
            remarked: bool = bool(found) or verdict not in ("pass", "met")
            checks.add(f"review:{record.get('kind')}", verdict == "block", remarked, words(found))
    if (folder / "events.jsonl").exists():
        for event in json_lines(read(folder / "events.jsonl", not_read)):
            data: dict = event.get("data") if isinstance(event.get("data"), dict) else {}
            if event.get("type") == "headless.decided" and "reviewer_block" in (data.get("reasons") or []):
                spec_blocks += 1  # spec-review.json keeps only the last verdict, so earlier blocks live in the events
                checks.add("review:spec", True)
            elif event.get("type") == "headless.checked":
                step: str = str(data.get("step"))
                document: Path = folder / step.removeprefix("draft:")
                cost: int = words(read(document, not_read)) if document.is_file() else 0
                checks.add(f"headless.check:{step}", data.get("ok") is False, cost=cost)
    if (folder / "spec-review.json").exists():
        text: str = read(folder / "spec-review.json", not_read)
        review: dict = as_dict(text)
        if not (review.get("verdict") == "BLOCK" and spec_blocks):  # already counted from the events
            checks.add("review:spec", review.get("verdict") == "BLOCK", bool(review.get("findings")), words(text))
    for feedback in folder.glob("feedback/round-*"):
        checks.add("feedback round", True, cost=sum(words(read(p, not_read)) for p in feedback.glob("*.md")))
    return records


def _overrides(project: Path, found: list[dict[str, Any]], checkout: Path, not_read: list[str]) -> list[dict[str, str]]:
    templates: Path = checkout / "src" / "cicadas" / "templates"
    default: dict = as_dict(read(templates / "lifecycle-default.json", [])).get("pr_boundaries", {})
    out: list[dict[str, str]] = []
    for build in found:
        path: Path = build["folder"] / "lifecycle.json"
        if path.exists() and default and as_dict(read(path, not_read)).get("pr_boundaries", default) != default:
            out.append({"build": build["name"], "what": "pull request boundaries differ from the default"})
    policy: Path = project / ".cicadas" / "review-policy.json"
    if policy.exists() and (templates / "review-policy.json").exists():
        if as_dict(read(policy, not_read)) != as_dict(read(templates / "review-policy.json", [])):
            out.append({"build": "(project)", "what": "review policy differs from the default"})
    return out


def collect(projects: list[Path], level: int, transcripts: Path | None, checkout: Path, since: date | None = None) -> dict[str, Any]:
    if level not in (1, 2, 3):
        raise ValueError("level must be 1, 2 or 3")
    if level == 3 and transcripts is None:
        raise ValueError("level 3 needs --transcripts")
    projects = [p.resolve() for p in projects]
    not_read: list[str] = []
    checks: Checks = Checks()
    sizes: dict[str, list[int]] = {}
    repeated: list[dict] = []
    cited: dict[tuple[str, str], list[int]] = {}
    skipped: list[dict[str, str]] = []
    overstated: list[dict[str, str]] = []
    overrides: list[dict[str, str]] = []
    names: list[dict[str, str]] = []
    unrecorded: int = 0
    amended: int = 0
    for project in projects:
        found: list[dict[str, Any]] = builds(project, since)
        overrides += _overrides(project, found, checkout, not_read)
        for build in found:
            folder: Path = build["folder"]
            names.append({"name": build["name"], "location": build["location"], "project": project.name})
            docs: dict[str, str] = {n: read(folder / n, not_read) for n in SPEC_DOCS if (folder / n).exists()}
            for name, text in docs.items():
                sizes.setdefault(name, []).append(words(text))
            for name in OTHER_DOCS:
                if (folder / name).exists():
                    sizes.setdefault(name, []).append(words(read(folder / name, not_read)))
            repeated += [{"build": build["name"], **r} for r in repeated_in(docs)]
            order: list[str] = list(docs)
            for index, name in enumerate(order):
                later: str = "\n".join([docs[n] for n in order[index + 1 :]]).lower()
                for heading in sections(docs[name]):
                    row: list[int] = cited.setdefault((name, heading), [0, 0])
                    row[0] += 1
                    row[1] += int(heading.lower() in later or f"#{slug(heading)}" in later)
            records: list[dict] = _checks_of(folder, checks, not_read)
            if (folder / "events.jsonl").exists():
                amended += sum(e.get("type") == "spec.amended" for e in json_lines(read(folder / "events.jsonl", not_read)))
            recording: bool = (folder / "checks.jsonl").exists()  # builds from before check records cannot show a skipped gate
            unrecorded += int(build["location"] == "archive" and not recording)
            skipped += [{"build": build["name"], "gate": str(r.get("kind")), "why": "skipped"} for r in records if r.get("type") == "skip"]
            tests: list[dict] = [r for r in records if r.get("type") == "tests"]
            if build["location"] == "archive" and recording:
                recorded: set[str] = {str(r.get("kind") or r.get("type")) for r in records} | {str(r.get("type")) for r in records}
                skipped += [{"build": build["name"], "gate": g, "why": "no record"} for g in ("tests", "code") if g not in recorded]
            ticks: list[str] = re.findall(r"^\s*- \[([ xX])\]", docs.get("tasks.md", ""), flags=re.M)
            if recording and ticks and " " not in ticks and (not tests or tests[-1].get("exit_code") != 0):
                overstated.append({"build": build["name"], "what": "every task ticked, but no passing test record"})
    instructions: Path = checkout / "src" / "cicadas"
    files: list[Path] = [instructions / "SKILL.md", instructions / "implementation.md", instructions / "headless" / "HEADLESS.md"]
    files += [p for d in ("operations", "reference", "emergence", "templates", "rubrics") for p in sorted((instructions / d).glob("*.md"))]
    return {
        "level": level,
        "since": since.isoformat() if since else None,
        "amendments": amended,
        "projects": [str(p) for p in projects],
        "transcripts": str(transcripts.resolve()) if level == 3 and transcripts else None,
        "builds": names,
        "documents": {n: {"count": len(v), "words_total": sum(v), "words_median": statistics.median(v)} for n, v in sizes.items()},
        "repeated": sorted(repeated, key=lambda r: -r["words"]),
        "uncited": [{"document": d, "section": s, "builds": b} for (d, s), (b, c) in sorted(cited.items(), key=lambda i: -i[1][0]) if not c],
        "instructions": {str(p.relative_to(instructions)): words(read(p, not_read)) for p in files if p.exists()},
        "checks": checks.as_dict(),
        "gates_skipped": skipped,
        "predates_recording": unrecorded,
        "overstated": overstated,
        "overrides": overrides,
        "history": [history(p, not_read, since) for p in projects] if level >= 2 else None,
        "tokens": token_totals(projects, transcripts, not_read, since) if level == 3 and transcripts else None,
        "not_read": not_read,
    }


def summary(facts: dict[str, Any]) -> str:
    """A short table for the terminal."""
    window: str = f" since {facts['since']}" if facts["since"] else ""
    out: list[str] = [
        f"Level {facts['level']}{window}: {len(facts['projects'])} project(s), {len(facts['builds'])} build(s)",
        "Words (not tokens) per document:",
    ]
    out += [f"  {n}: {d['count']} x, median {d['words_median']:.0f}" for n, d in facts["documents"].items()]
    out.append("Checks (runs / stopped work / only remarked):")
    out += [f"  {n}: {c['runs']} / {c['blocked']} / {c['remarked']}{'' if c['enough'] else '  (too few runs)'}" for n, c in facts["checks"].items()]
    gates: Counter[str] = Counter(g["gate"] for g in facts["gates_skipped"])
    out.append(f"Skipped gates: {dict(gates) or 'none'}. Overstated progress: {len(facts['overstated'])}. Overrides: {len(facts['overrides'])}.")
    if facts["predates_recording"]:
        out.append(f"{facts['predates_recording']} archived build(s) predate check records; their gates are unknown.")
    out.append(f"Spec amendments: {facts['amendments']}")
    if facts["level"] == 3:
        out.append(f"Tokens: {facts['tokens'] or 'not found'}")
    out += [f"Not read: {item}" for item in facts["not_read"]]
    return "\n".join(out)
