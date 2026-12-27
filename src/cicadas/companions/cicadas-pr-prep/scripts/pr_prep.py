#!/usr/bin/env python3
# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Collect evidence that a branch is ready for a pull request, and compute a verdict from it.

  pr_prep.py check                                    branch hygiene and Cicadas state
  pr_prep.py gate NAME --source FILE --run "CMD"      run one of the project's own checks
  pr_prep.py coverage --report FILE                   coverage of the lines this branch changed
  pr_prep.py record --from FILE                       store title, risks and judged results
  pr_prep.py verdict                                  READY, READY WITH NOTES or NOT READY
  pr_prep.py page                                     one HTML page for reviewers

Evidence is kept in .pr-prep/ at the repository root and counts only for the commit it was collected on.
The script never commits, pushes, fetches or rewrites history. Exit codes: 0 good, 1 bad, 2 could not evaluate.
"""

from __future__ import annotations

import argparse
import ast
import html
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

BLOCK: str = "block"
NOTE: str = "note"
READY: str = "READY"
READY_NOTES: str = "READY WITH NOTES"
NOT_READY: str = "NOT READY"
SCHEMA: int = 1
FOLDER: str = ".pr-prep"
TAIL_LINES: int = 40
TRIVIAL_LINES: int = 20
SIZES: tuple[str, ...] = ("small", "medium", "large")
SMALL_LIMIT: tuple[int, int] = (80, 6)  # changed lines, changed files
MEDIUM_LIMIT: tuple[int, int] = (500, 20)
# A change here is read more closely however small it is.
RISKY_RE: re.Pattern[str] = re.compile(
    r"(^|/)(migrations?|auth\w*|security|secrets?|permissions?)(/|\.|_|$)"
    r"|(^|/)(package\.json|pyproject\.toml|requirements[\w-]*\.txt|go\.mod|Cargo\.toml|Dockerfile)$|^\.github/",
    re.IGNORECASE,
)
SKIP_RE: re.Pattern[str] = re.compile(r"\s*(?:—|–|--|-)\s*skipped:\s*(\S.*?)\s*$", re.IGNORECASE)
DEFAULT_TIMEOUT: int = 1800
STATUSES: tuple[str, ...] = ("pass", "fail", "not-run", "n/a")
SPEC_FILES: tuple[str, ...] = ("tasks.md", "tweaklet.md", "buglet.md")
STRICT_REVIEW: tuple[str, ...] = ("feat/", "initiative/")
# Documentation and data: a coverage tool never measures these, so their absence from a report means nothing.
NOT_CODE: tuple[str, ...] = tuple(
    ".md .mdx .rst .txt .adoc .json .jsonl .toml .yaml .yml .ini .cfg .lock .csv .svg .png .jpg .jpeg .gif .ico .pdf .html .css .xml".split()
)
# The same pattern as review.py in the main skill; this script cannot import it.
VERDICT_RE: re.Pattern[str] = re.compile(r"\*\*Verdict:\s*(PASS WITH NOTES|BLOCK|PASS)\*\*")
STAMP_RE: re.Pattern[str] = re.compile(r"^\d{8}-?\d{6}-(.+)$")
STATE_RE: re.Pattern[str] = re.compile(r"^\.cicadas/(drafts|active|archive)/([^/]+)/.")
HEADLESS_RE: re.Pattern[str] = re.compile(r"^headless\(([^)]+)\)")
TASK_RE: re.Pattern[str] = re.compile(r"^\s*[-*] \[([ xX])\]\s+(.*)$")
HEADING_RE: re.Pattern[str] = re.compile(r"^(#{1,6})\s+(.*)$")
HUNK_RE: re.Pattern[str] = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
COMMENT_RE: re.Pattern[str] = re.compile(r"<!--.*?-->", re.DOTALL)


class PrepError(Exception):
    """The question could not be evaluated; main() turns this into exit 2."""


@dataclass(frozen=True)
class Finding:
    level: str
    message: str


@dataclass(frozen=True)
class Context:
    """The branch, what it is compared with, and the Cicadas work it belongs to."""

    root: Path
    branch: str
    head: str
    base: str
    target: str | None  # branch name for `open-pr --base`; None when the base is not a branch
    merge_base: str
    explicit_base: str | None
    registry: dict[str, Any]
    initiative: str | None
    spec_dir: Path | None

    @property
    def folder(self) -> Path:
        return self.root / FOLDER / re.sub(r"[^A-Za-z0-9._-]+", "-", self.branch)

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()


# --- git ---------------------------------------------------------------------------------------------------------


def run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git with output that user configuration cannot change; the index is not refreshed on disk."""
    config: list[str] = ["-c", "core.quotePath=false", "-c", "color.ui=false", "-c", "log.showSignature=false"]
    env: dict[str, str] = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        return subprocess.run(["git", *config, *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", env=env)
    except FileNotFoundError as e:
        raise PrepError("git is not installed") from e


def git(root: Path, *args: str) -> str:
    r = run_git(root, *args)
    if r.returncode != 0:
        raise PrepError(f"git {args[0]} failed: {r.stderr.strip() or f'exit {r.returncode}'}")
    return r.stdout


def resolve(root: Path, ref: str) -> str | None:
    """Commit id of a ref, or None."""
    if not ref or ref.startswith("-"):
        return None
    r = run_git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return r.stdout.strip() if r.returncode == 0 else None


def lines_of(text: str) -> list[str]:
    return [line for line in text.split("\n") if line]


def default_branch(root: Path) -> str:
    r = run_git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    if r.returncode == 0:
        return r.stdout.strip().removeprefix("refs/remotes/origin/")
    for name in ("main", "master"):
        if resolve(root, f"refs/heads/{name}") or resolve(root, f"refs/remotes/origin/{name}"):
            return name
    return "main"


# --- branch, base and initiative ---------------------------------------------------------------------------------


def initiative_name(folder: str) -> str:
    """Name of the work an archive folder holds: YYYYMMDD-HHMMSS-name or YYYYMMDDHHMMSS-name."""
    m = STAMP_RE.match(folder)
    return m.group(1) if m else folder


def branch_suffix(branch: str) -> str:
    return branch.split("/", 1)[1] if "/" in branch else branch


def find_specs(root: Path, name: str) -> Path | None:
    """Folder with the specs: active/, else the newest archive. A folder without a spec file counts only as a last resort."""
    state: Path = root / ".cicadas"
    active: Path = state / "active" / name
    archive: Path = state / "archive"
    archived: list[Path] = [p for p in archive.iterdir() if p.is_dir() and STAMP_RE.match(p.name)] if archive.is_dir() else []
    mine: list[Path] = sorted((p for p in archived if initiative_name(p.name) == name), key=lambda p: p.name.replace("-", "")[:14], reverse=True)
    for candidate in [active, *mine]:
        if any((candidate / f).is_file() for f in SPEC_FILES):
            return candidate
    return next((p for p in [active, *mine] if p.is_dir()), None)


def load_registry(root: Path) -> dict[str, Any]:
    path: Path = root / ".cicadas" / "registry.json"
    if not path.is_file():
        return {}
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise PrepError(f"cannot read {path}: {e}") from e
    return data if isinstance(data, dict) else {}


def choose_base(root: Path, branch: str, registry: dict[str, Any], explicit: str | None) -> tuple[str, str | None]:
    """(ref to compare with, branch name the PR targets). An explicit base is used exactly as given."""
    if explicit:
        if resolve(root, explicit) is None:
            raise PrepError(f"unknown base '{explicit}'; fetch it or pass another --base")
        name: str = explicit.removeprefix("refs/heads/").removeprefix("refs/remotes/")
        if resolve(root, f"refs/heads/{name}"):
            return explicit, name
        name = name.removeprefix("origin/")
        return explicit, name if resolve(root, f"refs/remotes/origin/{name}") else None
    entry: dict[str, Any] = registry.get("branches", {}).get(branch, {})
    initiative: str | None = entry.get("initiative")
    name = f"initiative/{initiative}" if branch.startswith("feat/") and initiative else default_branch(root)
    for ref in (f"origin/{name}", name):
        if resolve(root, ref):
            return ref, name
    raise PrepError(f"unknown base '{name}'; fetch it or pass --base")


def load_context(explicit_base: str | None) -> Context:
    top = run_git(Path.cwd(), "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        raise PrepError("not inside a git work tree")
    root: Path = Path(top.stdout.strip())
    symbolic = run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if symbolic.returncode != 0:
        raise PrepError("detached HEAD; check out the branch first")
    branch: str = symbolic.stdout.strip()
    head: str | None = resolve(root, "HEAD")
    if head is None:
        raise PrepError(f"{branch} has no commits yet")
    registry: dict[str, Any] = load_registry(root)
    ctx = Context(root, branch, head, "", None, "", None, registry, None, None)
    explicit: str | None = explicit_base or load_evidence(ctx).get("explicit_base")
    base, target = choose_base(root, branch, registry, explicit)
    if target == branch:
        raise PrepError(f"{branch} is the base branch itself; check out the branch you want to propose")
    merge_base = run_git(root, "merge-base", base, "HEAD")
    if merge_base.returncode != 0:
        raise PrepError(f"{branch} and {base} have no common commit (is this a shallow clone?)")
    initiative: str | None = registry.get("branches", {}).get(branch, {}).get("initiative")
    if initiative is None:
        suffix: str = branch_suffix(branch)
        registered: bool = branch.startswith("initiative/") and suffix in registry.get("initiatives", {})
        initiative = suffix if registered or find_specs(root, suffix) else None
    specs: Path | None = find_specs(root, initiative) if initiative else None
    return Context(root, branch, head, base, target, merge_base.stdout.strip(), explicit, registry, initiative, specs)


# --- diff --------------------------------------------------------------------------------------------------------


def unquote(path: str) -> str:
    """Undo git's quoting of unusual file names."""
    path = path.rstrip("\t")
    return str(ast.literal_eval(path)) if path.startswith('"') else path


def added_lines(ctx: Context) -> dict[str, dict[int, str]]:
    """Lines the branch added or changed, as {path: {line number: text}}."""
    options: list[str] = ["--unified=0", "--no-ext-diff", "--no-textconv", "-M", "--src-prefix=a/", "--dst-prefix=b/"]
    out: dict[str, dict[int, str]] = {}
    current: dict[int, str] = {}
    old_left = new_left = number = 0
    for line in git(ctx.root, "diff", *options, ctx.merge_base, "HEAD").split("\n"):
        if old_left > 0 or new_left > 0:  # inside a hunk, where any text may follow the first character
            if line.startswith("+"):
                current[number] = line[1:]
            if line.startswith(("+", " ")):
                number += 1
                new_left -= 1
            if line.startswith(("-", " ")):
                old_left -= 1
            continue
        hunk = HUNK_RE.match(line)
        if hunk:
            old_left, number, new_left = int(hunk.group(1) or 1), int(hunk.group(2)), int(hunk.group(3) or 1)
        elif line.startswith("+++ "):
            name: str = unquote(line[4:])
            current = {} if name == "/dev/null" else out.setdefault(name.removeprefix("b/"), {})
    return out


def size_of(ctx: Context) -> tuple[str, str]:
    """(size, why): how much a reader needs, from the lines, files and places changed."""
    paths: list[str] = code_paths(git(ctx.root, "diff", "--name-only", "--no-ext-diff", "--no-renames", ctx.merge_base, "HEAD"))
    lines: int = changed_line_count(ctx)
    size: int = 0 if lines <= SMALL_LIMIT[0] and len(paths) <= SMALL_LIMIT[1] else 1
    if lines > MEDIUM_LIMIT[0] or len(paths) > MEDIUM_LIMIT[1]:
        size = 2
    why: str = f"{lines} changed lines in {len(paths)} file{'' if len(paths) == 1 else 's'}"
    risky: list[str] = [p for p in paths if RISKY_RE.search(p)]
    if risky:
        size = min(size + 1, 2)
        why += f"; touches {short_list(risky, 3)}"
    return SIZES[size], why


def changed_line_count(ctx: Context) -> int:
    """Lines added plus lines removed outside .cicadas/."""
    total: int = 0
    for line in lines_of(git(ctx.root, "diff", "--numstat", "--no-ext-diff", "--no-renames", ctx.merge_base, "HEAD")):
        added, removed, path = line.split("\t", 2)
        if not unquote(path).startswith(".cicadas/") and added != "-":
            total += int(added) + int(removed)
    return total


# --- check: hygiene ----------------------------------------------------------------------------------------------


def short_list(items: list[str], limit: int = 5) -> str:
    return ", ".join(items[:limit]) + (f" and {len(items) - limit} more" if len(items) > limit else "")


def commits_of(ctx: Context) -> list[dict[str, Any]]:
    """The branch's own commits, newest first, without merges."""
    raw: str = git(ctx.root, "log", "--no-merges", "--no-renames", "--name-only", "--format=%x00%H%x1f%s", f"{ctx.merge_base}..HEAD")
    out: list[dict[str, Any]] = []
    for block in raw.split("\0")[1:]:
        first, _, rest = block.partition("\n")
        sha, _, subject = first.partition("\x1f")
        out.append({"sha": sha, "subject": subject, "paths": [unquote(p) for p in lines_of(rest)]})
    return out


def is_generated(root: Path, path: str) -> bool:
    """Files Cicadas or the system writes: branch.py's context.md at the root, and .DS_Store."""
    if Path(path).name == ".DS_Store":
        return True
    if path != "context.md":
        return False
    try:
        return (root / path).read_text(encoding="utf-8", errors="replace").startswith("# Worktree Context")
    except OSError:
        return False


def uncommitted(root: Path) -> list[str]:
    entries: list[str] = git(root, "status", "--porcelain", "-z", "--untracked-files=all").split("\0")
    out: list[str] = []
    skip: bool = False
    for entry in entries:
        if skip or not entry:  # a rename is followed by its old path
            skip = False
            continue
        code, path = entry[:2], entry[3:]
        skip = "R" in code or "C" in code
        if not (code == "??" and is_generated(root, path)):
            out.append(path)
    return out


def foreign_findings(ctx: Context, commits: list[dict[str, Any]]) -> list[Finding]:
    level: str = BLOCK if ctx.initiative else NOTE
    own: set[str] = {ctx.initiative, f"skill-{ctx.initiative}"} if ctx.initiative else set()  # type: ignore[arg-type]
    out: list[Finding] = []
    for c in commits:
        label: str = f"commit {c['sha'][:7]}"
        folders: set[str] = set()
        for path in c["paths"]:
            m = STATE_RE.match(path)
            name: str = "" if m is None else initiative_name(m.group(2)) if m.group(1) == "archive" else m.group(2)
            if m and name not in own:
                folders.add(f".cicadas/{m.group(1)}/{m.group(2)}/")
        if folders:
            where: str = short_list(sorted(folders))
            out.append(Finding(level, f"{label} touches {where} (work of another initiative); propose removing it from this branch"))
        headless = HEADLESS_RE.match(c["subject"])
        if headless and headless.group(1) in own:
            out.append(Finding(NOTE, f'{label} is a drafting step ("{c["subject"]}"); propose squashing it'))
        elif headless:
            out.append(Finding(level, f'{label} is a drafting step of other work ("{c["subject"]}"); propose removing it from this branch'))
    return out


def shared_findings(ctx: Context, commits: list[dict[str, Any]]) -> list[Finding]:
    """Commits that the base already has as a patch, or that a registered branch of other work also has."""
    out: list[Finding] = []
    for line in lines_of(git(ctx.root, "cherry", ctx.base, "HEAD")):
        if line.startswith("- "):
            out.append(Finding(NOTE, f"commit {line[2:9]} is already in {ctx.base} as the same change; propose dropping it"))
    others: dict[str, str] = {f"initiative/{n}": n for n in ctx.registry.get("initiatives", {})}
    others.update({b: e.get("initiative") or branch_suffix(b) for b, e in ctx.registry.get("branches", {}).items()})
    all_ids: list[str] = [c["sha"] for c in commits]
    for branch, initiative in others.items():
        ref: str | None = next((r for r in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}") if resolve(ctx.root, r)), None)
        if ref is None or branch in (ctx.branch, ctx.target) or initiative == ctx.initiative:
            continue
        unique: set[str] = set(lines_of(git(ctx.root, "rev-list", "HEAD", f"^{ctx.merge_base}", f"^{ref}")))
        shared: list[str] = [sha[:7] for sha in all_ids if sha not in unique]
        if shared:
            text: str = f"{len(shared)} commit(s) are also on {branch}, which is other work ({short_list(shared)}); check that they belong here"
            out.append(Finding(NOTE, text))
    return out


def conflict_findings(ctx: Context) -> list[Finding]:
    if resolve(ctx.root, ctx.base) == ctx.merge_base:
        return []  # the base has not moved since the branch started, so nothing can conflict
    r = run_git(ctx.root, "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", ctx.base, "HEAD")
    if r.returncode == 0:
        return []
    if r.returncode == 1:
        files: list[str] = sorted({f for f in r.stdout.split("\0")[1:] if f})
        return [Finding(BLOCK, f"Merge conflict with {ctx.base} in {short_list(files)}; merge the base and resolve it")]
    return [Finding(NOTE, f"Conflict check NOT RUN: this git cannot test a merge (2.38 or newer needed); test merging {ctx.base} by hand")]


def base_findings(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    if ctx.target is None:
        out.append(Finding(NOTE, f"The base {ctx.base} is not a branch, so the open-pr command has no --base; add the branch the PR targets"))
    elif ctx.base == f"origin/{ctx.target}" and resolve(ctx.root, f"refs/heads/{ctx.target}"):
        ahead: int = int(git(ctx.root, "rev-list", "--count", f"{ctx.base}..refs/heads/{ctx.target}"))
        if ahead:
            out.append(
                Finding(
                    NOTE,
                    f"Local {ctx.target} has {ahead} commit(s) that {ctx.base} lacks, and any of them on this branch count as its own; "
                    f"push {ctx.target}, or pass --base {ctx.target} to compare with the local one",
                )
            )
    return out


def marker_findings(ctx: Context) -> list[Finding]:
    markers: tuple[str, str] = ("<" * 7 + " ", ">" * 7 + " ")
    hits: list[str] = [f"{path}:{n}" for path, lines in added_lines(ctx).items() for n, text in lines.items() if text.startswith(markers)]
    return [Finding(BLOCK, f"Conflict markers were committed at {short_list(hits)}; resolve them")] if hits else []


# --- check: Cicadas ----------------------------------------------------------------------------------------------


def visible_lines(text: str) -> list[str]:
    """Lines outside fenced code blocks, without HTML comments."""
    out: list[str] = []
    fenced: bool = False
    for line in COMMENT_RE.sub("", text).splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            out.append(line)
    return out


def section(lines: list[str], branch: str) -> list[str] | None:
    """The part under the heading that names the branch, up to the next heading of the same or a higher level."""
    named: re.Pattern[str] = re.compile(rf"(?<![\w/.-]){re.escape(branch)}(?![\w/.-])")
    start: int | None = None
    level: int = 0
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if m is None:
            continue
        if start is not None and len(m.group(1)) <= level:
            return lines[start:i]
        if start is None and named.search(m.group(2)):
            start, level = i + 1, len(m.group(1))
    return lines[start:] if start is not None else None


def task_findings(ctx: Context, specs: Path) -> list[Finding]:
    out: list[Finding] = []
    present: list[str] = [f for f in SPEC_FILES if (specs / f).is_file()]
    if not present:
        return [Finding(NOTE, f"No task list found in {ctx.rel(specs)}/")]
    lines: list[str] = visible_lines((specs / present[0]).read_text(encoding="utf-8", errors="replace"))
    if ctx.branch.startswith("feat/"):
        own: list[str] | None = section(lines, ctx.branch)
        if own is None:
            out.append(Finding(NOTE, f"{present[0]} has no section for {ctx.branch}, so all its tasks were counted"))
        lines = lines if own is None else own
    for line in lines:
        m = TASK_RE.match(line)
        if not (m and m.group(1) == " " and not m.group(2).startswith("Open PR")):
            continue
        task: str = COMMENT_RE.sub("", m.group(2)).strip()
        skipped = SKIP_RE.search(task)
        if skipped:
            out.append(Finding(NOTE, f"Skipped task: {task[: skipped.start()]} ({skipped.group(1)})"))
        else:
            out.append(Finding(BLOCK, f"Unfinished task: {m.group(2).strip()}; finish it or correct {present[0]}"))
    return out


def criteria(ctx: Context, specs: Path) -> list[str]:
    """Acceptance criteria in scope, or the stated intent when the specs list none."""
    path: Path = specs / "approach.md"
    out: list[str] = []
    if path.is_file():
        lines: list[str] = visible_lines(path.read_text(encoding="utf-8", errors="replace"))
        if ctx.branch.startswith("feat/"):
            lines = section(lines, ctx.branch) or []
        inside: bool = False
        for line in lines:
            heading = HEADING_RE.match(line)
            bullet = re.match(r"^[-*] (?:\[[ xX]\]\s+)?(.*)$", line)
            if heading:
                inside = heading.group(2).strip().lower() == "acceptance criteria"
            elif inside and bullet:
                out.append(bullet.group(1).strip())
            elif inside and out and line.strip():
                out[-1] += f" {line.strip()}"
    if out:
        return out
    entry: dict[str, Any] = ctx.registry.get("branches", {}).get(ctx.branch) or ctx.registry.get("initiatives", {}).get(ctx.initiative) or {}
    intent: str = str(entry.get("intent") or "").strip()
    return ["The stated intent is met" + (f": {intent}" if intent else "")]


def parse_verdict(text: str) -> str | None:
    m = VERDICT_RE.search(text)
    return m.group(1) if m else None


def code_paths(names: str) -> list[str]:
    return [p for p in map(unquote, lines_of(names)) if not p.startswith(".cicadas/")]


def review_age(ctx: Context, path: Path) -> Finding | None:
    """Is the review older than the code? Judged by history, so archiving, rebasing or checking out does not matter.

    Counted after the commit that introduced the review: commits that are not in the base and touch anything outside
    .cicadas/, and merges whose result differs from the automatic merge (a conflict was resolved by hand).
    """
    rel: str = ctx.rel(path)
    level: str = BLOCK if ctx.branch.startswith(STRICT_REVIEW) else NOTE
    committed = run_git(ctx.root, "rev-parse", "--verify", "--quiet", f"HEAD:{rel}")
    if rel in uncommitted(ctx.root):
        return None  # reported as an uncommitted file
    if committed.returncode != 0:
        return Finding(NOTE, f"{rel} is ignored by git, so its age cannot be checked")
    blob: str = committed.stdout.strip()
    span: str = f"{ctx.merge_base}..HEAD"
    introduced: list[str] = lines_of(git(ctx.root, "log", "--reverse", "--topo-order", "--format=%H", f"--find-object={blob}", span))
    if not introduced:
        return Finding(level, f"{rel} belongs to earlier work, not to this branch; run the code review again")
    later: list[str] = []
    for line in lines_of(git(ctx.root, "rev-list", "--parents", "HEAD", f"^{introduced[0]}", f"^{ctx.base}")):
        sha, *parents = line.split()
        if len(parents) < 2:
            names: str = git(ctx.root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", sha)
        else:
            remerged = run_git(ctx.root, "show", "--remerge-diff", "--name-only", "--format=", sha)  # git 2.35 or newer
            names = remerged.stdout if remerged.returncode == 0 else git(ctx.root, "diff-tree", "--no-commit-id", "--cc", "--name-only", sha)
        if code_paths(names):
            later.append(sha[:7])
    if later:
        return Finding(level, f"The code review is older than the code ({short_list(later)} came later); run it again")
    return None


def saved_lines(ctx: Context) -> list[dict[str, Any]]:
    """The records `cicadas record` saved for this build; unreadable lines are skipped."""
    if ctx.spec_dir is None or not (ctx.spec_dir / "checks.jsonl").is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in lines_of((ctx.spec_dir / "checks.jsonl").read_text(encoding="utf-8", errors="replace")):
        try:
            item: Any = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            out.append(item)
    return out


def latest_verdicts(records: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    """The same rule as build_record.py in the main skill: the latest review by timestamp for each (branch, kind)."""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for record in sorted(records, key=lambda r: str(r.get("timestamp") or "")):
        kind: Any = record.get("kind")
        if record.get("type") != "review" or kind not in ("code", "security") or record.get("verdict") not in ("pass", "notes", "block"):
            continue
        branch: Any = record.get("branch")
        found[(branch if isinstance(branch, str) else "", str(record["kind"]))] = record
    return found


def saw(root: Path, review: dict[str, Any], blocked: dict[str, Any]) -> bool:
    """Whether the commit a review ran on contains the commit that was blocked. False when git cannot tell."""
    commits: list[str] = [str(blocked.get("commit") or ""), str(review.get("commit") or "")]
    if not all(re.fullmatch(r"[0-9a-f]{7,64}", commit) for commit in commits):
        return False
    return run_git(root, "merge-base", "--is-ancestor", *commits).returncode == 0


def blocked_reviews(ctx: Context) -> list[Finding]:
    """A code or security `block` still standing: this branch's on a partition, any branch's elsewhere."""
    latest: dict[tuple[str, str], dict[str, Any]] = latest_verdicts(saved_lines(ctx))
    partition: bool = ctx.branch.startswith("feat/")
    final: str = f"initiative/{ctx.initiative}" if partition else ctx.branch
    out: list[Finding] = []
    for (branch, kind), record in latest.items():
        if record.get("verdict") != "block" or (partition and branch not in (ctx.branch, "")):
            continue
        lifters: set[str] = {final} | ({ctx.branch} if partition and not branch else set())
        if any(
            (lift := latest.get((lifter, kind))) is not None
            and lift.get("verdict") != "block"
            and str(lift.get("timestamp") or "") > str(record.get("timestamp") or "")
            and (lifter != final or saw(ctx.root, lift, record))
            for lifter in lifters - {branch}
        ):
            continue
        out.append(Finding(BLOCK, f"The {kind} review blocked on {branch or 'an unrecorded branch'}; resolve its findings and review again"))
    return out


def saved_record(ctx: Context, kind: str) -> dict[str, Any] | None:
    """The latest thing `cicadas record` saved about a check, from the build's checks.jsonl."""
    if ctx.spec_dir is None or not (ctx.spec_dir / "checks.jsonl").is_file():
        return None
    found: dict[str, Any] | None = None
    listed: dict[str, Any] | None = None  # a skip or a bare count does not replace a check that lists each requirement
    for line in (ctx.spec_dir / "checks.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            item: Any = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and (item.get("type") == kind or (item.get("type") in ("review", "skip") and item.get("kind") == kind)):
            found = item
            if kind == "requirements" and item.get("type") == "review" and item.get("requirements"):
                listed = item
    return listed or found


def unchanged_since(ctx: Context, record: dict[str, Any]) -> bool:
    """Whether the code outside .cicadas/ is what it was when the result was saved."""
    commit: str = str(record.get("commit") or "")
    if not re.fullmatch(r"[0-9a-f]{7,64}", commit) or record.get("dirty"):
        return False
    return run_git(ctx.root, "diff", "--quiet", commit, "HEAD", "--", ".", ":(exclude).cicadas").returncode == 0


def saved_review(ctx: Context, record: dict[str, Any], level: str) -> list[Finding]:
    if record.get("type") == "skip":
        return [Finding(level, f"Code review was not run: {record.get('reason')}")]
    out: list[Finding] = []
    if not unchanged_since(ctx, record):
        out.append(Finding(level, "The code review is older than the code; run it again"))
    if record.get("verdict") == "notes":
        out.append(Finding(NOTE, "The code review passed with notes; read its findings"))
    if record.get("by") == "self":
        out.append(Finding(NOTE, "Code review was a self-review by the author"))
    return out


def requirement_findings(ctx: Context) -> list[Finding]:
    """What the saved final check says about the request. Only for an initiative's own branch."""
    if ctx.spec_dir is None or not ctx.branch.startswith("initiative/"):
        return []
    record: dict[str, Any] | None = saved_record(ctx, "requirements")
    if record is None or record.get("type") == "skip":
        return [Finding(NOTE, "No final check against the original request was saved")]
    out: list[Finding] = []
    results: Any = record.get("requirements")
    for item in results if isinstance(results, list) else []:
        if isinstance(item, dict) and item.get("result") == "not met":
            detail: str = f"{item.get('id')} ({item.get('evidence') or 'no evidence'})"
            out.append(Finding(BLOCK, f"Requirement not met: {detail}; finish it or record an amendment, then check again"))
    if not unchanged_since(ctx, record):
        out.append(Finding(NOTE, "The final check is older than the code; run it again"))
    if record.get("by") == "self":
        out.append(Finding(NOTE, "The final check was done by the same agent that built it"))
    return out


def with_saved(ctx: Context, items: dict[str, Any]) -> dict[str, Any]:
    """Fill in results already saved for this code, so nothing is run or judged twice."""
    out: dict[str, Any] = dict(items)
    tests: dict[str, Any] | None = saved_record(ctx, "tests")
    if tests and tests.get("type") == "tests" and unchanged_since(ctx, tests):
        passed: bool = tests.get("exit_code") == 0
        out.setdefault(
            "gate:tests",
            {"status": "pass" if passed else "fail", "command": str(tests.get("command", "")), "source": "checks.jsonl", "reason": "",
             "attribution": "" if passed else "unknown", **mark(ctx, False)},
        )
        coverage: Any = tests.get("coverage")
        if isinstance(coverage, dict) and "coverage" not in out:
            missed: dict[str, list[int]] = coverage.get("missed") or {}
            total: int = int(coverage.get("new_lines") or 0)
            out["coverage"] = {
                "status": "pass", "total": total, "covered": total - sum(map(len, missed.values())), "uncovered": missed,
                "not_measured": coverage.get("unmeasured") or [], **mark(ctx, False),
            }
    qa: dict[str, Any] | None = saved_record(ctx, "qa")
    if qa and "qa" not in out and (qa.get("type") == "skip" or unchanged_since(ctx, qa)):
        skipped: bool = qa.get("type") == "skip"
        status: str = "not-run" if skipped else "pass" if qa.get("exit_code") == 0 else "fail"
        out["qa"] = {"status": status, "evidence": str(qa.get("reason") if skipped else qa.get("command", "")), **mark(ctx, False)}
    return out


def review_findings(ctx: Context, specs: Path) -> list[Finding]:
    path: Path = specs / "review.md"
    level: str = BLOCK if ctx.branch.startswith(STRICT_REVIEW) else NOTE
    record: dict[str, Any] | None = saved_record(ctx, "code")
    blocks: list[Finding] = blocked_reviews(ctx)
    verdicts: dict[tuple[str, str], dict[str, Any]] = latest_verdicts(saved_lines(ctx))
    if any(kind == "code" for _, kind in verdicts):  # the records decide, so review.md is not read
        if ctx.branch.startswith("feat/"):
            record = verdicts.get((ctx.branch, "code")) or verdicts.get(("", "code"))
        else:  # by time, not file order: a union merge of checks.jsonl does not keep it
            record = max((v for (_, k), v in verdicts.items() if k == "code"), key=lambda v: str(v.get("timestamp") or ""))
        if record is None:
            return [*blocks, Finding(level, "No code review was recorded for this branch; run the code review")]
        return [*blocks, *saved_review(ctx, record, level)]
    if record:  # a skip
        if path.is_file() and "BLOCK" in VERDICT_RE.findall(path.read_text(encoding="utf-8", errors="replace")):
            blocks.append(Finding(BLOCK, "The code review verdict is BLOCK; resolve its blocking findings and review again"))
        return [*blocks, *saved_review(ctx, record, level)]
    if not path.is_file():
        return [*blocks, Finding(level, f"No code review: {ctx.rel(path)} does not exist; run the code review")]
    text: str = path.read_text(encoding="utf-8", errors="replace")
    verdict: str | None = "BLOCK" if "BLOCK" in VERDICT_RE.findall(text) else parse_verdict(text)
    out: list[Finding] = list(blocks)
    if verdict is None:
        out.append(Finding(level, f"{ctx.rel(path)} has no readable verdict; run the code review again"))
    elif verdict == "BLOCK":
        out.append(Finding(BLOCK, "The code review verdict is BLOCK; resolve its blocking findings and review again"))
    elif verdict == "PASS WITH NOTES":
        out.append(Finding(NOTE, "The code review verdict is PASS WITH NOTES; read its advisory findings"))
    age: Finding | None = review_age(ctx, path)
    if age:
        out.append(age)
    heading = re.search(r"^#+\s*Code Review:\s*(.+)$", text, re.MULTILINE)
    names: str = "|".join(re.escape(n) for n in (ctx.branch, branch_suffix(ctx.branch)))
    if heading is None:
        out.append(Finding(NOTE, "The code review does not say which branch it covers"))
    elif not re.search(rf"(?<![\w.-])({names})(?![\w/.-])", heading.group(1)):
        out.append(Finding(NOTE, f'The code review is for "{heading.group(1).strip()}", so it may cover only part of this branch'))
    return out


def required_items(ctx: Context) -> dict[str, str]:
    """Ids that need a recorded judgment, with their text."""
    out: dict[str, str] = {}
    if ctx.spec_dir:
        out.update({f"ac-{i}": text for i, text in enumerate(criteria(ctx, ctx.spec_dir), 1)})
        out["reflect"] = "Changes to what was asked for are recorded, and no spec misleads work that is not built yet"
    out["docs"] = "Documentation and release notes are up to date"
    out["qa"] = "Result of the QA pass"
    return out


def run_check(ctx: Context) -> tuple[list[dict[str, Any]], list[Finding]]:
    commits: list[dict[str, Any]] = commits_of(ctx)
    findings: list[Finding] = []
    if ctx.head == ctx.merge_base:
        findings.append(Finding(BLOCK, f"There are no commits beyond {ctx.base}; commit the work first"))
    findings += base_findings(ctx) + foreign_findings(ctx, commits) + shared_findings(ctx, commits) + conflict_findings(ctx)
    files: list[str] = uncommitted(ctx.root)
    if files:
        findings.append(Finding(BLOCK, f"Uncommitted files: {short_list(files)}; commit, ignore or remove them"))
    findings += marker_findings(ctx)
    if ctx.spec_dir:
        findings += task_findings(ctx, ctx.spec_dir) + review_findings(ctx, ctx.spec_dir) + requirement_findings(ctx)
    elif ctx.initiative:
        findings.append(Finding(BLOCK, f"The specs of initiative {ctx.initiative} were not found in .cicadas/active/ or .cicadas/archive/"))
    else:
        findings.append(Finding(NOTE, "No Cicadas initiative: there was no spec to check against"))
    return commits, findings


# --- evidence store ----------------------------------------------------------------------------------------------


def load_evidence(ctx: Context) -> dict[str, Any]:
    path: Path = ctx.folder / "evidence.json"
    fresh: dict[str, Any] = {"schema": SCHEMA, "branch": ctx.branch, "items": {}}
    if not path.is_file():
        return fresh
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise PrepError(f"cannot read {path} ({e}); delete it and collect the evidence again") from e
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("items"), dict):
        raise PrepError(f"{path} has an unknown format; delete it and collect the evidence again")
    return data if data.get("branch") == ctx.branch else fresh


def evidence_folder(ctx: Context) -> Path:
    """Create the folder; its own .gitignore keeps it out of `git status`."""
    ctx.folder.mkdir(parents=True, exist_ok=True)
    ignore: Path = ctx.root / FOLDER / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n")
    return ctx.folder


def save_evidence(ctx: Context, change: Callable[[dict[str, Any]], None], keep_verdict: bool = False) -> dict[str, Any]:
    """Apply a change to the stored evidence in one rename. New evidence invalidates an earlier verdict."""
    data: dict[str, Any] = load_evidence(ctx)
    if not keep_verdict:
        data.pop("verdict", None)
    data.update({"base": ctx.base, "merge_base": ctx.merge_base, "explicit_base": ctx.explicit_base})
    change(data)
    folder: Path = evidence_folder(ctx)
    tmp: Path = folder / f"evidence.json.tmp-{os.getpid()}"
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, folder / "evidence.json")
    return data


def mark(ctx: Context, dirty: bool) -> dict[str, Any]:
    return {"head": ctx.head, "merge_base": ctx.merge_base, "dirty": dirty}


def outdated(ctx: Context, item: dict[str, Any]) -> str:
    """Why an item does not count now, or an empty string when it does."""
    if item.get("head") != ctx.head:
        return f"it was collected on another commit ({str(item.get('head'))[:7]})"
    if item.get("merge_base") != ctx.merge_base:
        return "it was collected against another base"
    return "it was collected with uncommitted changes" if item.get("dirty") else ""


# --- gate --------------------------------------------------------------------------------------------------------


def run_command(command: str, cwd: Path, log: Path, timeout: int, append: bool = False) -> int | None:
    """Exit code, or None on a timeout. The whole process group is stopped, so nothing is left running."""
    with open(log, "ab" if append else "wb") as out:
        proc = subprocess.Popen(command, shell=True, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            return proc.wait(timeout=timeout)
        except BaseException as e:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):  # macOS reports the second for a group that just ended
                proc.kill()
            proc.wait()
            if isinstance(e, subprocess.TimeoutExpired):
                return None
            raise


def attribute(ctx: Context, command: str, setup: str | None, log: Path, timeout: int) -> str:
    """Run a failed command at the merge base, in a temporary worktree that is always removed."""
    parent: Path = Path(tempfile.mkdtemp(prefix="pr-prep-"))
    tree: Path = parent / "base"
    try:
        added = run_git(ctx.root, "-c", "core.hooksPath=/dev/null", "worktree", "add", "--detach", str(tree), ctx.merge_base)
        if added.returncode != 0:
            log.write_text(added.stderr)
            return "unknown"
        if setup and run_command(setup, tree, log, timeout) != 0:
            return "unknown"
        code: int | None = run_command(command, tree, log, timeout, append=bool(setup))
    finally:
        run_git(ctx.root, "worktree", "remove", "--force", "--force", str(tree))
        shutil.rmtree(parent, ignore_errors=True)
    if code is None or code in (126, 127):
        return "unknown"
    return "introduced" if code == 0 else "fails-at-base"


def check_gate_args(ctx: Context, args: argparse.Namespace) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.name):
        raise PrepError(f"gate name '{args.name}' may use only letters, digits, dot, dash and underscore")
    source: str = re.sub(r":\d+$", "", args.source)
    if not (ctx.root / source).is_file():
        raise PrepError(f"--source must name the project file the command comes from; '{args.source}' does not exist")
    if args.timeout <= 0:
        raise PrepError("--timeout must be positive")
    if args.run is not None and not args.run.strip():
        raise PrepError("--run needs a command")
    if args.not_run is None:
        return
    if not args.not_run.strip():
        raise PrepError("--not-run needs a reason")
    if args.setup:
        raise PrepError("--setup only applies to --run")
    old: dict[str, Any] = load_evidence(ctx)["items"].get(f"gate:{args.name}", {})
    observed: bool = bool(old.get("timed_out")) or (old.get("status") == "fail" and old.get("exit") not in (126, 127))
    if observed and not outdated(ctx, old):
        raise PrepError(f"{args.name} already ran on this commit and {'timed out' if old.get('timed_out') else 'failed'}; fix it or run it again")


def cmd_gate(ctx: Context, args: argparse.Namespace, say: Callable[[str], None]) -> tuple[int, dict[str, Any]]:
    check_gate_args(ctx, args)
    dirty: bool = bool(uncommitted(ctx.root))
    item: dict[str, Any] = {"status": "not-run", "source": args.source}
    tail: list[str] = []
    log_name: str = f"gate-{args.name}.log"
    if args.not_run is not None:
        item["reason"] = args.not_run.strip()
        say(f"[WARN] {args.name}: NOT RUN ({item['reason']})")
    else:
        log: Path = evidence_folder(ctx) / log_name
        code: int | None = run_command(args.run, ctx.root, log, args.timeout)
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-TAIL_LINES:]
        for line in tail:
            say(f"  | {line}")
        item.update({"command": args.run, "exit": code, "log": log_name})
        if code is None:
            item.update({"timed_out": True, "reason": f"timed out after {args.timeout} seconds"})
            say(f"[BLOCK] {args.name} {item['reason']}; fix the hang or raise --timeout")
        elif code == 0:
            item["status"] = "pass"
            say(f"[OK]   {args.name}: PASS (exit 0)")
        else:
            item["status"] = "fail"
            say(f"[WARN] {args.name} failed (exit {code}); running at the merge base")
            base_log: Path = ctx.folder / f"gate-{args.name}.base.log"
            item["attribution"] = attribute(ctx, args.run, args.setup, base_log, args.timeout)
            say(f"[BLOCK] {args.name}: FAIL, {item['attribution']}. Base log: {ctx.rel(base_log)}")
        say(f"        Full log: {ctx.rel(log)}")
    left: list[str] = uncommitted(ctx.root)
    if left:
        say(f"[WARN] This result does not count while files are uncommitted: {short_list(left)}")
    item.update(mark(ctx, dirty or bool(left)))
    save_evidence(ctx, lambda d: d["items"].update({f"gate:{args.name}": item}))
    ok: bool = item["status"] == "pass" or args.not_run is not None
    return (0 if ok else 1), {"base": ctx.base, "item": item, "tail": tail, "log": ctx.rel(ctx.folder / log_name)}


# --- coverage ----------------------------------------------------------------------------------------------------


Hits = dict[str, dict[int, int]]


def add_hit(hits: Hits, path: str, number: int, count: int) -> None:
    lines: dict[int, int] = hits.setdefault(path, {})
    lines[number] = max(lines.get(number, 0), count)


def read_lcov(text: str) -> Hits:
    hits: Hits = {}
    path: str | None = None
    for line in text.splitlines():
        key, _, value = line.strip().partition(":")
        if key == "SF":
            path = value
            hits.setdefault(path, {})
        elif key == "DA" and path is not None:
            number, count = value.split(",")[:2]
            add_hit(hits, path, int(number), int(float(count)))
        elif key == "end_of_record":
            path = None
    if not hits:
        raise ValueError("neither LCOV nor Cobertura XML")
    return hits


def read_cobertura(text: str) -> tuple[Hits, list[str]]:
    tree: ET.Element = ET.fromstring(text)
    if tree.tag != "coverage":
        raise ValueError("neither LCOV nor Cobertura XML")
    hits: Hits = {}
    for cls in tree.iter("class"):
        path: str = cls.get("filename", "")
        hits.setdefault(path, {})
        for line in cls.iter("line"):
            add_hit(hits, path, int(line.get("number", "")), int(line.get("hits", "")))
    return hits, [s.text.strip() for s in tree.iter("source") if s.text and s.text.strip()]


def match_path(root: Path, reported: str, sources: list[str], tracked: set[str]) -> str | None:
    """Repository path of a reported file: through a <source>, then as given, then by a suffix only one file has."""
    base: str = os.path.realpath(root)
    for prefix in [*sources, ""]:
        full: str = os.path.realpath(os.path.join(base, prefix, reported))
        rel: str = os.path.relpath(full, base).replace(os.sep, "/")
        if rel in tracked:
            return rel
    name: str = reported.replace("\\", "/").removeprefix("./")
    found: list[str] = [t for t in tracked if t.endswith(f"/{name}") or name.endswith(f"/{t}")]
    return found[0] if len(found) == 1 else None


def measure(ctx: Context, report: Path) -> dict[str, Any]:
    try:
        text: str = report.read_text(encoding="utf-8", errors="replace")
        hits, sources = read_cobertura(text) if text.lstrip().startswith("<") else (read_lcov(text), [])
    except (OSError, ValueError, ET.ParseError) as e:
        raise PrepError(f"cannot read coverage report {report}: {e}") from e
    if int(report.stat().st_mtime) < int(git(ctx.root, "log", "-1", "--format=%ct", "HEAD")):
        return {"status": "not-run", "reason": "the report is older than the latest commit; run the tests again"}
    tracked: set[str] = {p for p in git(ctx.root, "ls-files", "-z").split("\0") if p}
    measured: Hits = {}
    for reported, lines in hits.items():
        path: str | None = match_path(ctx.root, reported, sources, tracked)
        for number, count in lines.items() if path else ():
            add_hit(measured, path, number, count)  # type: ignore[arg-type]
        if path:
            measured.setdefault(path, {})
    covered = total = 0
    uncovered: dict[str, list[int]] = {}
    missing: list[str] = []
    changed: dict[str, dict[int, str]] = {p: n for p, n in sorted(added_lines(ctx).items()) if n and not p.startswith(".cicadas/")}
    for path, added in changed.items():
        if path not in measured:
            if Path(path).suffix.lower() not in NOT_CODE:
                missing.append(path)
            continue
        executable: list[int] = sorted(set(added) & set(measured[path]))
        missed: list[int] = [n for n in executable if measured[path][n] == 0]
        total += len(executable)
        covered += len(executable) - len(missed)
        if missed:
            uncovered[path] = missed
    if not set(changed) & set(measured):
        return {"status": "not-run", "reason": "the report contains no changed file", "not_measured": missing}
    return {"status": "pass", "covered": covered, "total": total, "uncovered": uncovered, "not_measured": missing}


def ranges(numbers: list[int]) -> str:
    parts: list[list[int]] = []
    for n in numbers:
        if parts and n == parts[-1][1] + 1:
            parts[-1][1] = n
        else:
            parts.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in parts)


def coverage_text(item: dict[str, Any]) -> str:
    covered, total = item["covered"], item["total"]
    share: str = f" ({covered * 100 // total}%)" if total else ""
    return f"Tests ran {covered} of {total}{share} of the executable lines this branch added or changed"


def cmd_coverage(ctx: Context, args: argparse.Namespace, say: Callable[[str], None]) -> tuple[int, dict[str, Any]]:
    report: Path = args.report if args.report.is_absolute() else ctx.root / args.report
    item: dict[str, Any] = {**measure(ctx, report), "report": str(args.report), **mark(ctx, bool(uncommitted(ctx.root)))}
    save_evidence(ctx, lambda d: d["items"].update({"coverage": item}))
    if item["status"] == "not-run":
        say(f"[WARN] Coverage NOT RUN: {item['reason']}")
        return 1, {"item": item}
    say(f"[OK]   {coverage_text(item)}")
    for path, numbers in item["uncovered"].items():
        say(f"[WARN] Not covered: {path}: {ranges(numbers)}")
    for path in item["not_measured"]:
        say(f"[WARN] Not measured: {path}")
    return 0, {"item": item}


# --- record ------------------------------------------------------------------------------------------------------


def filled(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_record(ctx: Context, data: Any, required: dict[str, str], stored: dict[str, Any]) -> list[str]:
    if not isinstance(data, dict):
        return ["the file must hold one JSON object"]
    errors: list[str] = [f"unknown key '{k}'" for k in data if k not in ("title", "risks", "items")]
    if "title" in data and (not filled(data["title"]) or "\n" in data["title"]):
        errors.append("title must be one line of text")
    risks: Any = data.get("risks", [])
    keys: set[str] = {"where", "why", "breaks"}
    if not isinstance(risks, list) or not all(isinstance(r, dict) and set(r) == keys and all(map(filled, r.values())) for r in risks):
        errors.append("risks must be a list of objects with where, why and breaks")
    items: Any = data.get("items", {})
    if not isinstance(items, dict):
        return [*errors, "items must be an object of id to result"]
    for key, item in items.items():
        if not isinstance(item, dict) or item.get("status") not in STATUSES or set(item) - {"status", "evidence"}:
            errors.append(f"{key}: needs a status ({', '.join(STATUSES)}) and evidence, nothing else")
        elif not filled(item.get("evidence")):
            errors.append(f"{key}: evidence is missing; for n/a and not-run give the reason")
        elif key.startswith("gate:"):
            gate: dict[str, Any] = stored.get(key, {})
            if item["status"] != "n/a" or gate.get("attribution") != "fails-at-base" or outdated(ctx, gate):
                errors.append(f"{key}: only a failure that also happens at the merge base, on this commit, can be accepted as n/a")
        elif key == "gates":
            if item["status"] != "n/a":
                errors.append("gates: only n/a can be recorded, for a project that has no checks")
        elif key not in required:
            errors.append(f"unknown id '{key}'; expected {', '.join(required)}, gates or gate:NAME")
        elif key == "reflect" and item["status"] == "n/a":
            errors.append("reflect: always applies when there are specs, so it cannot be n/a")
    return errors


def cmd_record(ctx: Context, args: argparse.Namespace, say: Callable[[str], None]) -> tuple[int, dict[str, Any]]:
    try:
        data: Any = json.loads(args.source_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PrepError(f"cannot read {args.source_file}: {e}") from e
    required: dict[str, str] = required_items(ctx)
    errors: list[str] = validate_record(ctx, data, required, load_evidence(ctx)["items"])
    if errors:
        raise PrepError("nothing was stored: " + "; ".join(errors))
    stamp: dict[str, Any] = mark(ctx, bool(uncommitted(ctx.root)))
    items: dict[str, Any] = data.get("items", {})

    def change(stored: dict[str, Any]) -> None:
        stored.update({k: data[k] for k in ("title", "risks") if k in data})
        for key, item in items.items():
            if key.startswith("gate:"):
                stored["items"][key]["accepted"] = item["evidence"]
            else:
                stored["items"][key] = {**item, "text": required.get(key, "The project has no checks to run"), **stamp}

    save_evidence(ctx, change)
    say(f"[OK]   Recorded {len(items)} result(s)")
    if stamp["dirty"]:
        say("[WARN] These results do not count while files are uncommitted")
    return 0, {"recorded": len(items)}


# --- verdict -----------------------------------------------------------------------------------------------------


def judge_gates(ctx: Context, items: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    observed: bool = False
    for key, item in sorted(items.items()):
        if not key.startswith("gate:"):
            continue
        name: str = key.removeprefix("gate:")
        old: str = outdated(ctx, item)
        if old:
            out.append(Finding(BLOCK, f"Gate {name} is NOT RUN: {old}; run it again"))
        elif item.get("timed_out"):
            out.append(Finding(BLOCK, f"Gate {name} {item['reason']}; fix the hang or raise --timeout"))
        elif item["status"] == "not-run":
            out.append(Finding(NOTE, f"Gate {name} is NOT RUN: {item['reason']}"))
        elif item["status"] == "fail" and item.get("accepted"):
            out.append(Finding(NOTE, f"Gate {name} fails, and also fails at the merge base: {item['accepted']}"))
        elif item["status"] == "fail" and item["attribution"] == "fails-at-base":
            out.append(Finding(BLOCK, f"Gate {name} fails (fails-at-base); compare both logs, then fix it or record why it is the same failure"))
        elif item["status"] == "fail":
            introduced: bool = item["attribution"] == "introduced"
            cause: str = "introduced by this branch" if introduced else "unknown whether the base fails too"
            action: str = "fix it" if introduced else "fix it, or make the base run work"
            out.append(Finding(BLOCK, f"Gate {name} fails ({cause}); {action}"))
        observed = observed or (not old and item["status"] in ("pass", "fail"))
    none: dict[str, Any] = items.get("gates", {})
    if none and not outdated(ctx, none):
        out.append(Finding(NOTE, f"No gates: {none['evidence']}"))
    elif not observed:
        out.append(Finding(BLOCK, "No gate was observed on this commit; run the project's own checks with `gate`"))
    return out


def judge_coverage(ctx: Context, items: dict[str, Any]) -> list[Finding]:
    item: dict[str, Any] | None = items.get("coverage")
    reason: str = "no report was given" if item is None else outdated(ctx, item) or item.get("reason", "")
    if item is None or reason:
        return [Finding(NOTE, f"Coverage NOT RUN: {reason}")]
    out: list[Finding] = [Finding(NOTE, f"Changed lines not covered in {path}: {ranges(numbers)}") for path, numbers in item["uncovered"].items()]
    if item["not_measured"]:
        out.append(Finding(NOTE, f"Changed files not measured by coverage: {short_list(item['not_measured'])}"))
    if not item["total"]:
        out.append(Finding(NOTE, "Coverage: the report has no executable line among the changed ones"))
    return out


def judge_recorded(ctx: Context, required: dict[str, str], items: dict[str, Any]) -> list[Finding]:
    out: list[Finding] = []
    for key, text in required.items():
        item: dict[str, Any] | None = items.get(key)
        old: str = "nothing was recorded" if item is None else outdated(ctx, item)
        level: str = NOTE if key == "qa" else BLOCK
        if item is None or old:
            out.append(Finding(level, f"{key} is NOT VERIFIED ({text}): {old}; check it and record the result"))
        elif item["status"] != "pass":
            word: str = judged_word(item["status"])
            out.append(Finding(NOTE if item["status"] == "n/a" else level, f"{key} is {word} ({text}): {item['evidence']}"))
    return out


def open_pr_command(ctx: Context, title: str | None) -> str:
    parts: list[str] = ["cicadas open-pr"]
    if ctx.target:
        parts.append(f"--base {shlex.quote(ctx.target)}")
    parts.append(f"--title {shlex.quote(title or 'TITLE')}")
    parts.append(f"--body-file {shlex.quote(ctx.rel(ctx.folder / 'description.md'))}")
    return " ".join(parts)


def cmd_verdict(ctx: Context, args: argparse.Namespace, say: Callable[[str], None]) -> tuple[int, dict[str, Any]]:
    data: dict[str, Any] = load_evidence(ctx)
    items: dict[str, Any] = with_saved(ctx, data["items"])
    required: dict[str, str] = required_items(ctx)
    size, why = (args.size, "set by hand") if args.size else size_of(ctx)
    findings: list[Finding] = run_check(ctx)[1] + judge_gates(ctx, items) + judge_recorded(ctx, required, items) + judge_coverage(ctx, items)
    if size != "small" and not data.get("risks"):
        findings.append(Finding(NOTE, "No risks were recorded; name the riskiest places for the reviewer"))
    if not data.get("title"):
        findings.append(Finding(NOTE, "No title was recorded; put one in the command below"))
    blockers: list[str] = [f.message for f in findings if f.level == BLOCK]
    notes: list[str] = [f.message for f in findings if f.level == NOTE]
    result: str = NOT_READY if blockers else READY_NOTES if notes else READY
    verdict: dict[str, Any] = {"result": result, "head": ctx.head, "merge_base": ctx.merge_base, "blockers": blockers, "notes": notes}
    verdict.update(size=size, why=why)
    data = save_evidence(ctx, lambda d: d.update({"verdict": verdict}), keep_verdict=True)
    (ctx.folder / "evidence.md").write_text(evidence_markdown(ctx, {**data, "items": items}, required), encoding="utf-8")
    say(result)
    say(f"Size: {size} ({why})")
    for text in blockers:
        say(f"[BLOCK] {text}")
    for text in notes:
        say(f"[WARN] {text}")
    command: str | None = None if blockers else open_pr_command(ctx, data.get("title"))
    say(f"Evidence for the description: {ctx.rel(ctx.folder / 'evidence.md')}")
    if command:
        say(f"Write {ctx.rel(ctx.folder / 'description.md')}, then run:\n  {command}")
    return (1 if blockers else 0), {**verdict, "command": command}


# --- evidence.md and page ----------------------------------------------------------------------------------------


def judged_word(status: str) -> str:
    """Words for judged results; PASS is kept for what the script saw succeed."""
    return {"pass": "MET", "fail": "NOT MET", "not-run": "NOT VERIFIED", "n/a": "N/A"}[status]


def gate_rows(ctx: Context, items: dict[str, Any]) -> list[list[str]]:
    rows: list[list[str]] = []
    for key, item in sorted(items.items()):
        if not key.startswith("gate:"):
            continue
        old: str = outdated(ctx, item)
        word: str = "NOT RUN" if old else {"pass": "PASS", "fail": "FAIL", "not-run": "NOT RUN"}[item["status"]]
        detail: str = old or item.get("reason", "") or item.get("attribution", "")
        if not old and item.get("accepted"):
            detail += f": {item['accepted']}"
        rows.append([key.removeprefix("gate:"), word, item.get("command", ""), item["source"], detail])
    return rows


def judged_rows(ctx: Context, required: dict[str, str], items: dict[str, Any]) -> list[list[str]]:
    rows: list[list[str]] = []
    for key, text in required.items():
        item: dict[str, Any] = items.get(key, {})
        old: str = outdated(ctx, item) if item else "nothing was recorded"
        rows.append([key, text, "NOT VERIFIED" if old else judged_word(item["status"]), old or item["evidence"]])
    return rows


def coverage_lines(ctx: Context, items: dict[str, Any]) -> list[str]:
    item: dict[str, Any] = items.get("coverage", {})
    if item and not outdated(ctx, item) and item["status"] == "pass":
        return [f"{coverage_text(item)}.", *(f.message + "." for f in judge_coverage(ctx, items))]
    return [f"{f.message}." for f in judge_coverage(ctx, items)]


GATE_HEAD: list[str] = ["Gate", "Result", "Command", "Defined in", "Detail"]
JUDGED_HEAD: list[str] = ["Id", "What", "Result", "Evidence"]


def markdown_table(head: list[str], rows: list[list[str]]) -> str:
    def cell(column: str, text: str) -> str:
        flat: str = " ".join(text.split()).replace("|", "\\|")
        if column != "Command" or not flat:
            return html.escape(flat, quote=False)
        return f"`` {flat} ``" if "`" in flat else f"`{flat}`"

    body: list[str] = ["| " + " | ".join(map(cell, head, row)) + " |" for row in rows]
    return "\n".join([f"| {' | '.join(head)} |", f"|{' --- |' * len(head)}", *body])


def summary_lines(ctx: Context, items: dict[str, Any]) -> list[str]:
    """What passed, one line each. Anything that did not pass is already in the blockers or notes."""
    out: list[str] = [f"{name.capitalize()}: pass" for name, result, *_ in gate_rows(ctx, items) if result == "PASS"]
    coverage: dict[str, Any] = items.get("coverage", {})
    if coverage and not outdated(ctx, coverage) and coverage["status"] == "pass":
        out.append(f"{coverage_text(coverage)}")
    return [html.escape(line, quote=False) for line in out]


def evidence_markdown(ctx: Context, data: dict[str, Any], required: dict[str, str]) -> str:
    """What goes under Evidence in the description: a few lines, with tables folded away for bigger changes."""
    verdict: dict[str, Any] = data["verdict"]
    items: dict[str, Any] = data["items"]
    parts: list[str] = [f"**{verdict['result']}** at commit {ctx.head[:12]}, compared with {ctx.base}."]
    passed: list[str] = summary_lines(ctx, items)
    if passed:
        parts.append("\n".join(f"- {line}" for line in passed))
    for title, texts in (("Blockers", verdict["blockers"]), ("Notes", verdict["notes"])):
        if texts:
            parts.append(f"**{title}**\n\n" + "\n".join(f"- {' '.join(html.escape(t, quote=False).split())}" for t in texts))
    if verdict.get("size") != "small":
        gates: list[list[str]] = gate_rows(ctx, items)
        tables: list[str] = [
            markdown_table(GATE_HEAD, gates) if gates else "No gate was run.",
            markdown_table(JUDGED_HEAD, judged_rows(ctx, required, items)),
        ]
        parts.append("<details><summary>Full evidence</summary>\n\n" + "\n\n".join(tables) + "\n\n</details>")
    return "\n\n".join(parts) + "\n"


STYLE: str = (
    "body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1a1a1a;background:#fff}"
    "table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:.4rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}"
    "pre{white-space:pre-wrap;border:1px solid #bbb;padding:1rem}"
)


def page_html(ctx: Context, data: dict[str, Any], required: dict[str, str], description: str) -> str:
    def esc(text: Any) -> str:  # = and ( are encoded too, so no collected text can look like an attribute or url()
        return html.escape(str(text)).replace("=", "&#61;").replace("(", "&#40;")

    def table(head: list[str], rows: list[list[str]]) -> str:
        cells: str = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>" for row in rows)
        return f"<table><thead><tr>{''.join(f'<th>{esc(h)}</th>' for h in head)}</tr></thead><tbody>{cells}</tbody></table>"

    def bullets(texts: list[str], empty: str) -> str:
        return "<ul>" + "".join(f"<li>{esc(t)}</li>" for t in texts) + "</ul>" if texts else f"<p>{esc(empty)}</p>"

    items: dict[str, Any] = with_saved(ctx, data["items"])
    verdict: dict[str, Any] = data["verdict"]
    title: str = esc(data.get("title") or ctx.branch)
    risks: list[list[str]] = [[r["where"], r["why"], r["breaks"]] for r in data.get("risks", [])]
    gates: list[list[str]] = gate_rows(ctx, items)
    sections: list[tuple[str, str]] = [
        ("Blockers", bullets(verdict["blockers"], "None")),
        ("Notes", bullets(verdict["notes"], "None")),
        ("Riskiest places", table(["Where", "Why", "What breaks"], risks) if risks else "<p>None recorded</p>"),
        ("Gates", table(GATE_HEAD, gates) if gates else "<p>NOT RUN</p>"),
        ("Coverage", bullets(coverage_lines(ctx, items), "NOT RUN")),
        ("Judged by the agent", table(JUDGED_HEAD, judged_rows(ctx, required, items))),
        ("Description", f"<pre>{esc(description)}</pre>"),
    ]
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">"
        f"<title>{title}</title><style>{STYLE}</style></head><body>\n<h1>{title}</h1>\n"
        f"<p><strong>{esc(verdict['result'])}</strong>: {esc(ctx.branch)} at {esc(ctx.head[:12])}, compared with {esc(ctx.base)}</p>\n"
        + "\n".join(f"<h2>{esc(name)}</h2>\n{body}" for name, body in sections)
        + "\n</body></html>\n"
    )


def cmd_page(ctx: Context, _: argparse.Namespace, say: Callable[[str], None]) -> tuple[int, dict[str, Any]]:
    data: dict[str, Any] = load_evidence(ctx)
    verdict: dict[str, Any] = data.get("verdict") or {}
    description: Path = ctx.folder / "description.md"
    changed: int = changed_line_count(ctx)
    reason: str = ""
    if not verdict or outdated(ctx, verdict) or uncommitted(ctx.root):
        reason = "there is no verdict for the current state; run `verdict` first"
    elif not description.is_file():
        reason = f"{ctx.rel(description)} does not exist; write the description first"
    elif changed < TRIVIAL_LINES:
        reason = f"the change is trivial ({changed} lines outside .cicadas/); the description is enough"
    if reason:
        say(f"[WARN] No page: {reason}")
        return 1, {"page": None, "reason": reason}
    page: Path = ctx.folder / "page.html"
    page.write_text(page_html(ctx, data, required_items(ctx), description.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
    say(f"[OK]   {ctx.rel(page)}")
    return 0, {"page": ctx.rel(page)}


# --- command line ------------------------------------------------------------------------------------------------


def cmd_check(ctx: Context, args: argparse.Namespace, say: Callable[[str], None]) -> tuple[int, dict[str, Any]]:
    if args.base:
        save_evidence(ctx, lambda d: None)  # remember it for the other commands
    commits, findings = run_check(ctx)
    items: dict[str, Any] = load_evidence(ctx)["items"]
    required: list[dict[str, Any]] = [
        {"id": key, "text": text, "recorded": key in items and not outdated(ctx, items[key])} for key, text in required_items(ctx).items()
    ]
    say(f"Branch {ctx.branch} against {ctx.base} ({len(commits)} commit{'' if len(commits) == 1 else 's'})")
    say(f"Initiative: {ctx.initiative or 'none'}" + (f", specs in {ctx.rel(ctx.spec_dir)}/" if ctx.spec_dir else ""))
    for c in commits:
        say(f"  {c['sha'][:7]} {c['subject']}")
    for f in findings:
        say(f"[{'BLOCK' if f.level == BLOCK else 'WARN'}] {f.message}")
    if not findings:
        say("[OK]   Nothing to report")
    for r in required:
        if not r["recorded"]:
            say(f"[TODO] {r['id']}: {r['text']}")
    out: dict[str, Any] = {
        "branch": ctx.branch,
        "base": ctx.base,
        "target": ctx.target,
        "merge_base": ctx.merge_base,
        "head": ctx.head,
        "initiative": ctx.initiative,
        "specs": ctx.rel(ctx.spec_dir) if ctx.spec_dir else None,
        "commits": [{"sha": c["sha"], "subject": c["subject"]} for c in commits],
        "findings": [asdict(f) for f in findings],
        "required": required,
    }
    return (1 if any(f.level == BLOCK for f in findings) else 0), out


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--base", metavar="REF", help="branch the PR targets; used exactly as given and remembered")
    common.add_argument("--json", action="store_true", help="print one JSON object on stdout")
    parser = argparse.ArgumentParser(prog="pr_prep.py", description="Collect evidence that a branch is ready for a pull request.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", parents=[common], help="branch hygiene and Cicadas state").set_defaults(func=cmd_check)
    gate = commands.add_parser("gate", parents=[common], help="run one of the project's own checks")
    gate.add_argument("name")
    gate.add_argument("--source", required=True, metavar="FILE", help="project file the command comes from (FILE or FILE:LINE)")
    what = gate.add_mutually_exclusive_group(required=True)
    what.add_argument("--run", metavar="CMD", help="shell command, run at the repository root")
    what.add_argument("--not-run", metavar="REASON", help="record why it cannot run here")
    gate.add_argument("--setup", metavar="CMD", help="command that prepares the temporary worktree at the merge base")
    gate.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, metavar="SEC", help=f"default {DEFAULT_TIMEOUT}")
    gate.set_defaults(func=cmd_gate)
    coverage = commands.add_parser("coverage", parents=[common], help="coverage of the changed lines")
    coverage.add_argument("--report", type=Path, required=True, metavar="FILE", help="LCOV or Cobertura XML")
    coverage.set_defaults(func=cmd_coverage)
    record = commands.add_parser("record", parents=[common], help="store title, risks and judged results")
    record.add_argument("--from", dest="source_file", type=Path, required=True, metavar="FILE", help="JSON file")
    record.set_defaults(func=cmd_record)
    verdict = commands.add_parser("verdict", parents=[common], help="compute the verdict")
    verdict.add_argument("--size", choices=SIZES, help="how much detail to write; worked out from the change by default")
    verdict.set_defaults(func=cmd_verdict)
    commands.add_parser("page", parents=[common], help="write one HTML page for reviewers").set_defaults(func=cmd_page)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    def say(text: str) -> None:
        if not args.json:
            print(text, flush=True)

    try:
        code, out = args.func(load_context(args.base), args, say)
    except (PrepError, OSError) as e:
        print(f"[ERR]  {e}", file=sys.stderr)
        if args.json:
            print(json.dumps({"error": str(e)}))
        return 2
    if args.json:
        print(json.dumps(out, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
