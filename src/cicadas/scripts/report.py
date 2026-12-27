# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Write one self-contained HTML page: can this build be trusted, and what is left to do.

    cicadas.py report INITIATIVE [--output PATH]
    cicadas.py report INITIATIVE --changes      (differences from the request, as Markdown)

Exit codes: 0 page written (also when records are missing or malformed),
1 unknown name or the page cannot be written.
"""

import argparse
import html
import os
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from report_changes import Changes, Row, as_markdown
from report_evidence import OPEN, Build, Result, Task, evaluate_gates, load, split_skip
from report_view import FAILED, MEASURED, NOT_RUN, NOTES, PASSED, STALE, UNRECORDED, Branch, Check, View, make_view
from utils import ensure_ignore_rules, get_project_root

# Documents in the order a reader wants them: (file name, label).
DOCUMENTS: tuple[tuple[str, str], ...] = (
    ("requirements.md", "requirements"),
    ("technical-brief.md", "technical brief"),
    ("prd.md", "PRD"),
    ("operator-experience.md", "operator experience"),
    ("ux.md", "experience"),
    ("tech-design.md", "tech design"),
    ("approach.md", "approach"),
    ("tasks.md", "tasks"),
    ("decisions.md", "decisions"),
    ("review.md", "review"),
    ("buglet.md", "buglet"),
    ("tweaklet.md", "tweaklet"),
)

KINDS: dict[str, str] = {"initiative": "Initiative", "tweak": "Tweak", "bug": "Bug"}

TODO_LIMIT: int = 10

SYMBOLS: dict[str, str] = {PASSED: "✓", NOTES: "!", FAILED: "✗", NOT_RUN: "✗", UNRECORDED: "?", STALE: "!", MEASURED: ""}

STYLE: str = """
:root { color-scheme: light dark; --bg: #ffffff; --fg: #1e293b; --dim: #475569; --line: #cbd5e1;
  --good: #166534; --warn: #9a3412; --bad: #b91c1c; --link: #1d4ed8; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #0f172a; --fg: #e2e8f0; --dim: #b6c2d2; --line: #334155;
    --good: #86efac; --warn: #fdba74; --bad: #fca5a5; --link: #93c5fd; }
}
body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--fg);
  max-width: 52rem; margin: 0 auto; padding: 1.5rem; line-height: 1.5; overflow-wrap: anywhere; }
h1 { font-size: 1.4rem; margin: 0; }
h2 { font-size: 1.05rem; margin: 0 0 .5rem; }
h3 { font-size: .95rem; margin: 1rem 0 .5rem; }
section { border: 1px solid var(--line); border-radius: .6rem; padding: 1rem; margin: 0 0 1rem; }
section.verdict { border-left: .4rem solid var(--warn); }
section.verdict.ok { border-left-color: var(--good); }
a { color: var(--link); }
.dim { color: var(--dim); font-size: .9rem; }
ol.flow li { margin: .15rem 0; }
table { border-collapse: collapse; width: 100%; }
th, td { border-top: 1px solid var(--line); text-align: left; vertical-align: top; padding: .45rem .5rem; }
th { overflow-wrap: normal; font-size: .95rem; }
.state { font-weight: 600; white-space: nowrap; }
.s-passed { color: var(--good); } .s-notes, .s-out-of-date, .s-not-recorded { color: var(--warn); }
.s-failed, .s-not-run { color: var(--bad); }
.warn { color: var(--warn); }
.changes td, .changes th { width: 20%; font-size: .9rem; }
.changes .text { white-space: pre-line; }
pre { white-space: pre-wrap; font-size: .85rem; border-left: 2px solid var(--line); padding-left: .6rem; }
svg { width: 100%; height: auto; }
svg path { fill: none; stroke: var(--fg); stroke-width: 2; }
svg circle { fill: var(--fg); }
svg text { fill: var(--fg); font-size: 12px; }
svg .dim { fill: var(--dim); font-size: 11px; }
svg .warn { fill: var(--warn); font-size: 11px; }
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _other_tasks(build: Build, gates: list[Result]) -> list[Task]:
    """Unchecked, unskipped tasks that no gate already covers."""
    covered: set[int] = {e.line for g in gates for e in g.evidence if e.line is not None}
    final_pr_task: str = f"Open PR: {build.final_branch} "
    return [
        t
        for t in build.tasks
        if not t.checked
        and t.line not in covered
        and split_skip(t.text)[1] is None
        and not f"{t.text.replace('**', '').replace('`', '')} ".startswith(final_pr_task)
    ]


def _is_pending(gate: Result) -> bool:
    return gate.state == OPEN and any(e.pending for e in gate.evidence)


def _generated_line(build: Build, gates: list[Result], now: datetime) -> str:
    line: str = f"Generated {now:%Y-%m-%d %H:%M} UTC"
    if not build.git.available:
        return line + ". Git evidence is unavailable, so merges, worktrees and pull requests were not checked."
    if build.git.head:
        line += f" from commit {build.git.head}"
    reasons: dict[str, str] = {"canon": "canon commit (archive not committed)", "final-pr": "final PR (not merged)"}
    pending: list[str] = [reasons.get(g.id, g.label) for g in gates if _is_pending(g)]
    if pending:
        return f"{line}. Not known yet: {', '.join(pending)}. Run the command again after the merge."
    return line + "."


def _todo_list(items: list[str]) -> str:
    shown: str = "".join(f"<li>{esc(item)}</li>" for item in items[:TODO_LIMIT])
    if len(items) <= TODO_LIMIT:
        return f"<ol>{shown}</ol>"
    rest: str = "".join(f"<li>{esc(item)}</li>" for item in items[TODO_LIMIT:])
    return f'<ol>{shown}</ol><details><summary>{len(items) - TODO_LIMIT} more</summary><ol start="{TODO_LIMIT + 1}">{rest}</ol></details>'


def _href(target: Path, output: Path) -> str:
    relative: str = os.path.relpath(target.resolve(), output.resolve().parent)
    return quote(relative.replace(os.sep, "/"), errors="replace")


def _map(view: View, kind: str) -> str:
    """The branch graph: the default branch, the build's branch and one row per feature branch."""
    base: Branch = view.base
    height: int = 130 + 55 * len(view.branches)
    dashed: str = "" if base.merged else ' stroke-dasharray="5 5"'
    parts: list[str] = [
        '<path d="M10 30H710" opacity=".35"/>',
        '<path d="M40 30C70 30 70 80 100 80H600"/>',
        f'<path d="M600 80C640 80 640 30 680 30"{dashed}/>',
        '<circle cx="40" cy="30" r="5"/><circle cx="100" cy="80" r="5"/><circle cx="680" cy="30" r="5"/>',
        '<text x="10" y="18">default branch</text>',
        f'<text x="710" y="18" text-anchor="end">{"merged" if base.merged else "not merged yet"}</text>',
        f'<text x="100" y="68">{esc(base.name)} <tspan class="dim">· {esc(base.worktree)}</tspan></text>',
    ]
    for index, branch in enumerate(view.branches):
        y: int = 130 + 55 * index
        start: int = 110 + 12 * index
        join: int = 530 + 12 * index
        back: str = f"C{join - 30} {y} {join - 30} 80 {join} 80" if branch.merged else ""
        parts.append(f'<path d="M{start} 80C{start + 30} 80 {start + 10} {y} {start + 50} {y}H{join - 60}{back}"/>')
        if branch.merged:
            parts.append(f'<circle cx="{join}" cy="80" r="5"/>')
        state: str = "✓ merged" if branch.merged else "no merge found"
        parts.append(f'<text x="330" y="{y - 6}" text-anchor="middle">{esc(branch.name)}</text>')
        note: str = f"{esc(state)} · {esc(branch.worktree)}"
        parts.append(f'<text class="{"warn" if branch.warn else "dim"}" x="330" y="{y + 16}" text-anchor="middle">{note}</text>')
    label: str = f"{base.name}: " + ", ".join(f"{b.name} {'merged' if b.merged else 'not merged'}, {b.worktree}" for b in view.branches)
    return f'<svg viewBox="0 0 720 {height if view.branches else 120}" role="img" aria-label="{esc(label)}">{"".join(parts)}</svg>'


def _row(check: Check) -> str:
    symbol: str = SYMBOLS.get(check.status, "")
    more: str = f"<details><summary>{esc(check.more_label)}</summary><pre>{esc(check.more)}</pre></details>" if check.more else ""
    return (
        f'<tr><th scope="row">{esc(check.label)}</th>'
        f'<td><span class="state s-{esc(check.status.replace(" ", "-"))}"><span aria-hidden="true">{symbol}</span> {esc(check.headline)}</span></td>'
        f"<td>{esc(check.detail)}{more}</td></tr>"
    )


def _changes_table(rows: list[Row], build: Build, output: Path) -> str:
    out: list[str] = []
    for row in rows:
        source: str = esc(row.source)
        if row.recorded:
            source = f'<a href="{esc(_href(build.folder / row.doc, output))}#{esc(row.anchor)}">{source}</a>'
        for text, warn in row.source_notes:
            source += f'<br><span class="{"warn" if warn else "dim"}">{"! " if warn else ""}{esc(text)}</span>'
        note: str = f'<br><span class="dim">{esc(row.note)}</span>' if row.note else ""
        view: str = f'<span class="{"warn" if row.doubtful else ""}">{"! " if row.doubtful else ""}{esc(row.view)}</span>'
        cells: str = "".join(f'<td class="text">{esc(text)}</td>' for text in (row.original, row.built, row.why))
        out.append(f"<tr>{cells}<td>{source}</td><td>{view}{note}</td></tr>")
    head: str = "".join(f'<th scope="col">{name}</th>' for name in ("Original", "Built", "Why", "Source", "Reviewer\u2019s view"))
    return f'<table class="changes"><thead><tr>{head}</tr></thead><tbody>{"".join(out)}</tbody></table>'


def _changes(changes: Changes | None, build: Build, output: Path) -> str:
    """The section on differences from the request; empty for a tweak, a bug or a draft."""
    if changes is None:
        return ""
    parts: list[str] = [f"<p><strong>{esc(changes.headline)}</strong></p>"]
    if changes.independence:
        kind: str = "dim" if changes.independent else "warn"
        parts.append(f'<p class="{kind}">{"" if changes.independent else "! "}{esc(changes.independence)}. {esc(changes.models)}</p>')
    if changes.silent_edits:
        edits: str = "".join(f"<li>{esc(item)}</li>" for item in changes.silent_edits)
        parts.append(f'<p class="warn">The original wording was changed without an amendment:</p><ul>{edits}</ul>')
    if changes.unmet:
        parts.append(f'<p class="warn">Not met:</p><ul>{"".join(f"<li>{esc(item)}</li>" for item in changes.unmet)}</ul>')
    if changes.rows:
        parts.append(_changes_table(changes.rows, build, output))
    if changes.design:
        parts.append(f"<h3>Design decisions that changed</h3>{_changes_table(changes.design, build, output)}")
    parts += [f'<p class="dim">{esc(remark)}</p>' for remark in changes.remarks]
    return f"<section>\n<h2>What changed from the original request</h2>\n{''.join(parts)}\n</section>\n"


def render(build: Build, gates: list[Result], output: Path, view: View) -> str:
    """The page as HTML. Every value taken from a file or git is escaped here."""
    flow: str = "".join(f"<li>{esc(step)}</li>" for step in view.flow)
    heading: str = "Still open after the merge" if view.verdict == "merged" else "What you need to do"
    links: list[str] = [f'<a href="{esc(view.pr_url)}">Pull request</a>'] if view.pr_url else ["Pull request: not recorded"]
    links += [
        f'<a href="{esc(_href(build.folder / name, output))}">{esc(label)}</a>' for name, label in DOCUMENTS if (build.folder / name).is_file()
    ]
    records: str = "".join(f"<li>{esc(r.name)}: {esc(r.status)}{f' ({esc(r.note)})' if r.note else ''}</li>" for r in build.records)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(build.name)} build report</title>
<style>{STYLE}</style>
</head>
<body>
<section class="verdict{" ok" if view.ready else ""}">
<h1>{esc(build.name)}: {esc(view.verdict)}</h1>
<p class="dim">{esc(KINDS[build.kind])}</p>
{f"<h2>{heading}</h2>{_todo_list(view.todo)}" if view.todo else "<p>Nothing is left for you to do.</p>"}
</section>
<section>
<h2>What was built</h2>
<p>{esc(view.description or "No description was found in the specs.")}</p>
{f'<ol class="flow">{flow}</ol>' if flow else ""}
<p>{" · ".join(links)}</p>
</section>
{_changes(view.changes, build, output)}<section>
<h2>Build map</h2>
{_map(view, build.kind)}
</section>
<section>
<h2>Can you trust it?</h2>
<table><tbody>{"".join(_row(c) for c in view.checks)}</tbody></table>
<p class="dim">{esc(view.also)}</p>
</section>
<p class="dim">{esc(_generated_line(build, gates, datetime.now(UTC)))}</p>
<details><summary>Records used</summary><ul>{records}</ul></details>
</body>
</html>
"""


def page(build: Build, output: Path, root: Path) -> str:
    gates: list[Result] = evaluate_gates(build)
    return render(build, gates, output, make_view(build, gates, _other_tasks(build, gates), root))


def _shown(path: Path) -> str:
    cwd: Path = Path.cwd()
    return str(path.relative_to(cwd)) if path.is_relative_to(cwd) else str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the HTML build report for one initiative, tweak or bug.")
    parser.add_argument("initiative", help="Initiative name, or a full archive folder name")
    parser.add_argument("--output", default=None, help="Output path (default: report.html in the initiative folder)")
    parser.add_argument("--changes", action="store_true", help="Print what changed from the original request as Markdown and write no page")
    args: argparse.Namespace = parser.parse_args()

    build: Build | None = load(args.initiative, get_project_root())
    if build is None:
        print(f"[ERR]  No draft, active or archived initiative named '{args.initiative}'.")
        return 1
    if args.changes:
        gates: list[Result] = evaluate_gates(build)
        changes: Changes | None = make_view(build, gates, [], get_project_root()).changes
        print(as_markdown(changes) if changes else "Tweaks, bug fixes and drafts have no list of changes.", end="" if changes else "\n")
        return 0
    ensure_ignore_rules(get_project_root())
    output: Path = Path(args.output) if args.output else build.folder / "report.html"
    # a committed link could overwrite any file; a path given with --output is the user's own choice
    if not args.output and (output.is_symlink() or not build.folder.resolve().is_relative_to((get_project_root() / ".cicadas").resolve())):
        print(f"[ERR]  Not written: {_shown(output)} or its folder is a link. Pass --output.")
        return 1
    text: str = page(build, output, get_project_root())
    try:
        output.write_text(text, encoding="utf-8", errors="replace")
    except OSError as error:
        print(f"[ERR]  Could not write {_shown(output)}: {error.strerror}")
        return 1
    print(f"Generated: {_shown(output)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
