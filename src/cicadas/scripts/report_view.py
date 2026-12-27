# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Turn a loaded `Build` into what the report page says: verdict, to-do list,
description, user flow, build map and check rows.

A ticked task is never read as a passed check: without a saved result the
row says "not recorded".
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from build_record import (
    CHECKS_FILE,
    CODE_ONLY,
    FINDINGS_LIMIT,
    GATE_KINDS,
    blocking_reviews,
    findings_path,
    latest_verdicts,
    read_lines,
    read_worktree_log,
)
from report_changes import Changes, collect, final_check, unmet
from report_evidence import DONE, OPEN, SKIPPED, Build, Result, _git, _time, partition_merge, split_skip
from worktrees import list_worktrees

PASSED: str = "passed"
NOTES: str = "notes"
FAILED: str = "failed"
NOT_RUN: str = "not run"
UNRECORDED: str = "not recorded"
STALE: str = "out of date"
MEASURED: str = "measured"

FLOW_LIMIT: int = 8
DESCRIPTION_HEADINGS: tuple[str, ...] = ("summary", "what", "goal", "why", "intent")
KNOWN_GATES: frozenset[str] = frozenset(
    ("tests", "lint", "code-review", "security", "alignment", "qa", "reflect", "docs", "manual", "canon", "final-pr")
)


@dataclass(frozen=True)
class Check:
    label: str
    status: str
    headline: str
    detail: str = ""
    more_label: str = ""
    more: str = ""  # plain text shown expanded on request


@dataclass(frozen=True)
class Branch:
    name: str
    merged: bool
    worktree: str
    warn: bool = False


@dataclass
class View:
    verdict: str = ""
    ready: bool = False
    todo: list[str] = field(default_factory=list)
    description: str = ""
    flow: list[str] = field(default_factory=list)
    pr_url: str | None = None
    base: Branch | None = None
    branches: list[Branch] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    also: str = ""
    changes: Changes | None = None  # only for an initiative that was kicked off


def clean(text: str) -> str:
    """A task or spec line as a plain sentence: no ids, requirement tags or Markdown marks."""
    text = re.sub(r"<!--.*?-->", "", text)
    text = re.sub(r"\s*\((?:FR|NFR|US)-?\d+(?:,\s*(?:FR|NFR|US)-?\d+)*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return " ".join(text.replace("**", "").replace("`", "").split())


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _paragraph(text: str) -> str:
    """The first prose paragraph of the section that says what and why, else of the document."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.DOTALL)
    text = re.sub(r"<!--.*?-->|```.*?```", "", text, flags=re.DOTALL)
    sections: list[str] = re.split(r"(?m)^(?=#{2,} )", text)
    for wanted in DESCRIPTION_HEADINGS:
        sections.sort(key=lambda s: 0 if re.match(rf"#+ +{wanted}\b", s, re.IGNORECASE) else 1)
        if re.match(rf"#+ +{wanted}\b", sections[0], re.IGNORECASE):
            break
    for block in re.split(r"\n\s*\n", "\n\n".join(sections)):
        lines: list[str] = [line.strip() for line in block.splitlines() if line.strip() and not line.startswith("#")]
        if lines and not re.match(r"[-*|>{]|\d+\.|Source:", lines[0]):
            return clean(" ".join(lines))
    return ""


def description(build: Build) -> str:
    found: str = _paragraph(_read(build.folder / "requirements.md"))
    if found:
        return found
    for name in ("prd.md", "technical-brief.md", "tweaklet.md", "buglet.md"):
        match: re.Match[str] | None = re.match(r"\A---\n(.*?)\n---\n", _read(build.folder / name), re.DOTALL)
        summary: re.Match[str] | None = re.search(r'^summary:\s*"?(.+?)"?\s*$', match.group(1), re.MULTILINE) if match else None
        if summary and "{" not in summary.group(1):
            return clean(summary.group(1))
    return build.summary or build.intent


def user_flow(build: Build) -> list[str]:
    """Numbered steps under the first "flow" or "journey" heading of the experience spec."""
    for name in ("ux.md", "operator-experience.md"):
        steps: list[str] = []
        inside: bool = False
        for line in re.sub(r"<!--.*?-->", "", _read(build.folder / name), flags=re.DOTALL).splitlines():
            if line.startswith("#"):
                if steps:
                    break
                inside = inside or bool(re.search(r"\b(flow|journey)s?\b", line, re.IGNORECASE))
                if inside and line.startswith("## ") and not re.search(r"\b(flow|journey)s?\b", line, re.IGNORECASE):
                    inside = False
                continue
            item: re.Match[str] | None = re.match(r"\s?\d+\.\s+(.*\S)", line)
            if inside and item and not item.group(1).startswith("{"):
                steps.append(re.split(r"(?<=[.!?])\s+(?=[A-Z])", clean(item.group(1)))[0])
        if steps:
            return steps[:FLOW_LIMIT]
    return []


# ── Checks ───────────────────────────────────────────────────────────────────


def _latest(records: list[dict], kind: str) -> dict | None:
    """The last record about a check; a skip and a result replace each other, except for the final check."""
    if kind == "requirements":
        return final_check(records)
    for record in reversed(records):
        if record.get("type") == kind or (record.get("type") in ("review", "skip") and record.get("kind") == kind):
            return record
    return None


def _changed_since(build: Build, root: Path, record: dict) -> bool:
    """Whether code outside .cicadas/ differs between the recorded commit and the build's final code."""
    commit: object = record.get("commit")
    if not build.git.available or not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{7,64}", commit):
        return False
    final: str = "HEAD"
    for ref in (f"refs/heads/{build.final_branch}", f"refs/remotes/origin/{build.final_branch}", build.git.archive_commit):
        if ref and _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"):
            final = ref
            break
    return _git(root, "diff", "--quiet", commit, final, "--", *CODE_ONLY) is None


def _fallback(label: str, gate: Result | None) -> Check:
    """A row for a check with no saved result."""
    if gate and gate.state == SKIPPED:
        return Check(label, NOT_RUN, "Not run", clean(gate.evidence[0].text))
    if gate and gate.state == DONE:
        return Check(label, UNRECORDED, "Not recorded", "A task is ticked, but no result was saved.")
    if gate and gate.state == OPEN:
        return Check(label, NOT_RUN, "Not run", "Its task is still unticked.")
    return Check(label, UNRECORDED, "Not recorded", "Nothing was saved about this check.")


def _run_checks(build: Build, root: Path, records: list[dict], kind: str, label: str, gate: Result | None) -> Check:
    record: dict | None = _latest(records, kind)
    if record is None:
        return _fallback(label, gate)
    if record.get("type") == "skip":
        return Check(label, NOT_RUN, "Not run", str(record.get("reason", "")))
    tests: dict = record.get("tests") if isinstance(record.get("tests"), dict) else {}
    counts: str = f"{tests.get('passed')} of {tests.get('total')} passed" if tests else ""
    command: str = str(record.get("command", ""))
    detail: str = f"Run on commit {str(record.get('commit'))[:7]}" + (", with uncommitted changes." if record.get("dirty") else ".")
    failures: str = "\n".join(str(f) for f in tests.get("failures") or [])
    if record.get("exit_code") != 0 or tests.get("failed"):
        return Check(label, FAILED, counts or "Failed", detail, "Failing tests" if failures else "Command", failures or command)
    if _changed_since(build, root, record):
        return Check(label, STALE, "Out of date", "The code changed after this result was saved.")
    return Check(label, PASSED, counts or "Passed (count not recorded)", detail, "Command", command)


def _coverage_checks(build: Build, root: Path, records: list[dict]) -> list[Check]:
    record: dict | None = _latest(records, "tests")
    coverage: object = record.get("coverage") if record else None
    if not record or not isinstance(coverage, dict):
        return [Check(label, UNRECORDED, "Not recorded", "No coverage file was saved.") for label in ("New code covered", "All code covered")]
    if _changed_since(build, root, record):
        return [Check(label, STALE, "Out of date", "The code changed after this was measured.") for label in ("New code covered", "All code covered")]
    missed: dict = coverage.get("missed") or {}
    unmeasured: list = coverage.get("unmeasured") or []
    lines: str = "\n".join(f"{name}: {', '.join(map(str, numbers))}" for name, numbers in missed.items())
    detail: str = f"{sum(map(len, missed.values()))} of {coverage.get('new_lines', 0)} new lines not tested."
    if unmeasured:
        detail += f" Not measured at all: {', '.join(map(str, unmeasured))}."
    new: object = coverage.get("new_pct")
    total: object = coverage.get("total_pct")
    return [
        Check("New code covered", MEASURED, f"{new}%" if new is not None else "No new lines measured", detail, "Which lines" if lines else "", lines),
        Check("All code covered", MEASURED, f"{total}%" if total is not None else "Not measured"),
    ]


def _findings(build: Build, record: dict, kind: str) -> str:
    """The findings in an older record, else the local file for that branch; '' leaves the verdict alone."""
    if record.get("findings") or kind not in GATE_KINDS:
        return str(record.get("findings") or "")
    try:
        path: Path = findings_path(build.folder, str(record.get("branch") or ""), kind)
        return path.read_text(encoding="utf-8", errors="replace")[:FINDINGS_LIMIT]
    except OSError:
        return ""


def _review_check(build: Build, root: Path, records: list[dict], kind: str, label: str, gate: Result | None) -> Check:
    blocked: list[dict] = [r for r in blocking_reviews(records, build.final_branch, root) if r.get("kind") == kind]
    record: dict | None = blocked[-1] if blocked else _latest(records, kind)
    noted: list[str] = []
    shown: dict | None = None  # set when another review than the newest one has the notes
    if not blocked and record and record.get("type") == "review" and kind in GATE_KINDS:
        # the newest verdict by time, not by file order; notes on any branch still show
        latest: list[tuple[tuple[str, str], dict]] = [(key, r) for key, r in latest_verdicts(records).items() if key[1] == kind]
        if latest:
            record = max(latest, key=lambda item: str(item[1].get("timestamp") or ""))[1]
            noted = sorted(key[0] for key, r in latest if r.get("verdict") == "notes")
            if noted:  # the review that left the notes gives reviewer, model and findings
                shown = max((r for _, r in latest if r.get("verdict") == "notes"), key=lambda r: str(r.get("timestamp") or ""))
    # review.md still counts when the only thing saved about code review is that it was skipped
    skipped_over_block: bool = bool(
        record
        and record.get("type") == "skip"
        and kind == "code"
        and gate
        and any(e.source == "review.md" and "BLOCK" in e.text for e in gate.evidence)
    )
    if record is None or skipped_over_block:
        if kind == "code" and build.review is not None and gate and any(e.source == "review.md" for e in gate.evidence):
            text: str = next(e.text for e in gate.evidence if e.source == "review.md")
            status: str = FAILED if "BLOCK" in text else NOTES if "NOTES" in text else PASSED
            headline: str = {FAILED: "Blocked", NOTES: "Passed with notes"}.get(status, "Passed")
            return Check(label, status, headline, "Reviewer and model not recorded.", "Review", build.review)
        return _fallback(label, gate)
    if record.get("type") == "skip":
        return Check(label, NOT_RUN, "Not run", str(record.get("reason", "")))
    verdict: object = record.get("verdict")
    status: str = {"pass": PASSED, "notes": NOTES}.get(verdict, FAILED)
    if noted:
        status = NOTES
    if unmet(record):
        status = FAILED
    headline: str = {PASSED: "Passed", NOTES: "Passed with notes", FAILED: "Blocked"}[status]
    if "of" in record:
        headline = f"{record.get('met')} of {record.get('of')} met"
        if record.get("met") != record.get("of") and status == PASSED:
            status = NOTES
    author: dict = shown or record  # `record`, the newest, still says whether the code changed since
    who: str = "Separate reviewer, not the author." if author.get("by") == "separate" else "Self-review: the author checked their own work."
    detail: str = f"{who} Model (as reported by the agent): {author.get('model', 'not given')}."
    if any(noted):
        detail = f"Notes on {', '.join(n for n in noted if n)}. {detail}"
    if blocked:
        detail = f"Blocked on {record.get('branch') or 'an unrecorded branch'}. {detail}"
    elif _changed_since(build, root, record):
        return Check(label, STALE, "Out of date", "The code changed after this review. " + detail)
    findings: str = _findings(build, author, kind)
    return Check(label, status, headline, detail, "Findings" if findings else "", findings)


def checks(build: Build, root: Path, records: list[dict], gates: list[Result]) -> list[Check]:
    by_id: dict[str, Result] = {g.id: g for g in gates}
    rows: list[Check] = [_run_checks(build, root, records, "tests", "Tests pass", by_id.get("tests"))]
    rows += _coverage_checks(build, root, records)
    rows.append(_run_checks(build, root, records, "qa", "Functional (QA) test", by_id.get("qa")))
    lint: Result | None = by_id.get("lint")
    if lint and lint.state != DONE:
        rows.append(_fallback("Lint", lint))
    rows.append(_review_check(build, root, records, "code", "Code review", by_id.get("code-review")))
    rows.append(_review_check(build, root, records, "security", "Security review", by_id.get("security")))
    rows.append(_review_check(build, root, records, "requirements", "Meets requirements", by_id.get("alignment")))
    rows += [_fallback(g.label, g) for g in gates if g.id not in KNOWN_GATES]
    return rows


# ── Build map ────────────────────────────────────────────────────────────────


def _worktree_note(build: Build, root: Path, branch: str, live: list[dict], log: list[dict]) -> tuple[str, bool]:
    """(what happened to the branch's worktree, whether it is still on disk)."""
    for entry in live[1:]:
        if entry.get("branch") == branch and Path(entry["path"]).is_dir():
            changes: str = _git(Path(entry["path"]), "status", "--porcelain", "--", *CODE_ONLY) or ""
            count: int = len(changes.splitlines())
            return ("worktree still there" + (f", {count} uncommitted file{'s' if count > 1 else ''}" if count else "")), True
    for entry in reversed(log):
        when = _time(entry.get("timestamp"))
        if entry.get("branch") != branch or (build.kickoff and when and when < build.kickoff):
            continue
        if entry.get("action") == "removed":
            return "worktree removed", False
        return "worktree gone, not removed by Cicadas", False
    return "worktree not recorded", False


def build_map(build: Build, root: Path) -> tuple[Branch, list[Branch]]:
    live: list[dict] = list_worktrees(root) if build.git.available else []
    log: list[dict] = read_worktree_log(root) if build.git.available else []
    base_note, _ = _worktree_note(build, root, build.final_branch, live, log)
    base = Branch(build.final_branch, any(m.on_default and m.brought_archive for m in build.git.merges), base_note)
    branches: list[Branch] = []
    for name in build.partitions if build.kind == "initiative" else ():
        merged: bool = partition_merge(build, name) is not None
        note, present = _worktree_note(build, root, name, live, log)
        branches.append(Branch(name, merged, note, warn=merged and present))
    return base, branches


# ── To do and verdict ────────────────────────────────────────────────────────


def _todo(build: Build, gates: list[Result], other: list, rows: list[Check], branches: list[Branch], merged: bool) -> list[str]:
    """What is left for the reader. After a merge, nothing asks for a decision about merging."""
    items: list[str] = []
    for row in rows:
        if row.status == FAILED:
            lead: str = "Merged with a failure to fix" if merged else "Fix or accept what failed"
            items.append(f"{lead}: {row.label} ({row.headline}).")
        elif row.status == STALE:
            lead = "Merged with an out-of-date result" if merged else "Run this again, the code changed since"
            items.append(f"{lead}: {row.label}.")
        elif row.status == NOTES:
            lead = "Merged with review notes to read" if merged else "Read the notes and decide whether to accept them"
            items.append(f"{lead}: {row.label}.")
    manual: Result | None = next((g for g in gates if g.id == "manual"), None)
    if manual and manual.state == OPEN:
        unticked: list[str] = [clean(e.text.partition(': ')[2]) for e in manual.evidence if e.state == OPEN and e.line is not None]
        items += [f"Check by hand: {text.removeprefix('Manual verification: ')}" for text in unticked]
    items += [f"Unfinished task: {clean(t.text)}" for t in other if split_skip(t.text)[1] is None]
    items += [f"{r.name} is malformed and was not fully read: {r.note}" for r in build.records if r.status == "malformed"]
    missing: list[str] = [row.label for row in rows if row.status in (UNRECORDED, NOT_RUN)]
    if missing:
        lead = "Merged without these checks" if merged else "Decide whether to merge without these"
        items.append(f"{lead}: {', '.join(missing)}.")
    stray: list[str] = [b.name for b in branches if b.warn]
    if stray:
        items.append(f"Remove the leftover worktrees of merged branches: {', '.join(stray)}.")
    return items


def _changes_todo(changes: Changes, merged: bool) -> list[str]:
    """What the reader must judge about differences from the request."""
    lead: str = "Merged with approved wording changed silently" if merged else "Restore the approved wording and record the change as an amendment"
    items: list[str] = [f"{lead}: {edit}" for edit in changes.silent_edits]
    for row in changes.rows:
        what: str = clean((row.title or row.original).splitlines()[0]).rstrip(".")
        if not row.recorded:
            items.append(f"{'Merged with' if merged else 'Decide whether to accept'} a difference the builder did not record: {what}.")
        elif row.looser:
            items.append(f"{'Merged with' if merged else 'Decide whether to accept'} a loosened requirement: {what}.")
    return items


def _also(gates: list[Result], gate_id: str, label: str) -> str:
    """One sentence about work the reader need not act on, quoting the task when it proves nothing."""
    gate: Result | None = next((g for g in gates if g.id == gate_id), None)
    if gate and gate.state == DONE:
        return f"{label}: updated."
    if gate and gate.state == SKIPPED:
        return f"{label}: skipped."
    quoted: str = f" ({clean(gate.evidence[0].text)})" if gate and gate.evidence else ""
    return f"{label}: not confirmed{quoted}."


def make_view(build: Build, gates: list[Result], other: list, root: Path) -> View:
    records: list[dict] = read_lines(build.folder / CHECKS_FILE)
    view = View(description=description(build), flow=user_flow(build))
    view.checks = checks(build, root, records, gates)
    view.base, view.branches = build_map(build, root)

    final: Result | None = next((g for g in gates if g.id == "final-pr"), None)
    links: list[str] = [e.url for e in (final.evidence if final else ()) if e.url]
    links += [str(r["url"]) for r in reversed(records) if r.get("type") == "pr" and str(r.get("url", "")).startswith("https://")]
    links += [
        str(e["data"]["url"])
        for e in reversed(build.events)
        if e.get("type") == "pr.opened" and isinstance(e.get("data"), dict) and str(e["data"].get("url", "")).startswith("https://")
    ]
    view.pr_url = links[0] if links else None

    merged: bool = bool(final and final.state == DONE)
    if build.kind == "initiative" and build.location != "draft":
        record: dict | None = final_check(records)
        stale: bool = bool(record and record.get("type") == "review" and _changed_since(build, root, record))
        view.changes = collect(build.folder, root, records, stale)
        view.todo = _changes_todo(view.changes, merged)
    view.todo += _todo(build, gates, other, view.checks, view.branches, merged)
    view.ready = not view.todo
    view.verdict = "merged" if merged else "ready to merge" if view.ready else "not ready to merge"
    if not merged and view.ready:
        view.todo = ["Merge the pull request."]

    view.also = " ".join(_also(gates, gate_id, label) for gate_id, label in (("docs", "Docs"), ("canon", "Project reference (canon)")))
    return view
