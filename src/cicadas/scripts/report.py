# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Write one self-contained HTML page showing where a build stands.

    cicadas.py report INITIATIVE [--output PATH]

Exit codes: 0 page written (also when records are missing or malformed),
1 unknown name or the page cannot be written.
"""

import argparse
import html
import os
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from report_evidence import (
    CURRENT,
    DONE,
    NO_RECORD,
    NOT_REACHED,
    OPEN,
    SKIPPED,
    Build,
    Evidence,
    Result,
    Task,
    evaluate_gates,
    evaluate_stages,
    load,
    split_skip,
)
from utils import get_project_root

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

SYMBOLS: dict[str, str] = {
    DONE: "✓",
    CURRENT: "▶",
    NOT_REACHED: "·",
    OPEN: "o",
    SKIPPED: "–",
    NO_RECORD: "?",
}

KINDS: dict[str, str] = {"initiative": "Initiative", "tweak": "Tweak", "bug": "Bug"}

ATTENTION_LIMIT: int = 10

STYLE: str = """
:root { color-scheme: light dark; --bg: #ffffff; --fg: #1e293b; --dim: #475569; --line: #cbd5e1;
  --done: #166534; --current: #1d4ed8; --open: #9a3412; --other: #475569; --link: #1d4ed8; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #0f172a; --fg: #e2e8f0; --dim: #b6c2d2; --line: #334155;
    --done: #86efac; --current: #93c5fd; --open: #fdba74; --other: #b6c2d2; --link: #93c5fd; }
}
body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--fg);
  max-width: 60rem; margin: 0 auto; padding: 1.5rem; line-height: 1.5; overflow-wrap: anywhere; }
h1 { font-size: 1.5rem; margin: 0; }
h2 { font-size: 1rem; text-transform: uppercase; letter-spacing: .05em; border-bottom: 1px solid var(--line);
  margin-top: 2rem; }
a { color: var(--link); }
.dim { color: var(--dim); font-size: .9rem; }
.state { font-weight: 600; white-space: nowrap; }
.s-done { color: var(--done); } .s-current { color: var(--current); } .s-open { color: var(--open); }
.s-skipped, .s-no-record, .s-not-reached { color: var(--other); }
ol.flow { display: flex; flex-wrap: wrap; gap: .5rem; list-style: none; padding: 0; }
ol.flow li { border: 1px solid var(--line); border-radius: .4rem; padding: .4rem .6rem; max-width: 16rem; }
ul { padding-left: 1.2rem; }
table { border-collapse: collapse; width: 100%; }
th, td { border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; padding: .35rem .5rem; }
th, td:first-child { overflow-wrap: normal; white-space: nowrap; }
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _state(state: str) -> str:
    return f'<span class="state s-{esc(state.replace(" ", "-"))}"><span aria-hidden="true">{SYMBOLS.get(state, "")}</span> {esc(state)}</span>'


def _evidence(item: Evidence) -> str:
    text: str = f'{esc(item.text)} <span class="dim">({esc(item.source)})</span>'
    if item.url:
        text += f' <a href="{esc(item.url)}">pull request</a>'
    return text


def _evidence_cell(evidence: tuple[Evidence, ...]) -> str:
    if not evidence:
        return "No clear record"
    first: str = _evidence(evidence[0])
    if len(evidence) == 1:
        return first
    rest: str = "".join(f"<li>{_evidence(e)}</li>" for e in evidence[1:])
    return f"{first}<details><summary>{len(evidence) - 1} more</summary><ul>{rest}</ul></details>"


def _is_pending(gate: Result) -> bool:
    return gate.state == OPEN and any(e.pending for e in gate.evidence)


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


def _status_line(build: Build, gates: list[Result], stages: list[Result], other: int) -> str:
    final: Result | None = next((g for g in gates if g.id == "final-pr"), None)
    if final and final.state == DONE:
        url: str | None = next((e.url for e in final.evidence if e.url), None)
        number: str = url.rsplit("/", 1)[-1] if url else ""
        lead: str = f'Merged in <a href="{esc(url)}">PR #{esc(number)}</a>.' if url else "Merged."
    elif build.location == "archive":
        lead = f"Archived. Final PR: {esc(final.state if final else NO_RECORD)}."
    else:
        current: list[str] = [s.label for s in stages if s.state == CURRENT]
        lead = f"Current stage: {esc(', '.join(current))}." if current else "All stages finished."
    counts: str = ", ".join(f"{sum(g.state == state for g in gates)} {state}" for state in (DONE, OPEN, SKIPPED, NO_RECORD))
    tasks: str = f"{other} other open task{'s' if other != 1 else ''}." if other else "No other open tasks."
    return f"<p><strong>{lead}</strong> Gates: {counts}. {tasks}</p>"


def _generated_line(build: Build, gates: list[Result], now: datetime) -> str:
    line: str = f"Generated {now:%Y-%m-%d %H:%M} UTC"
    if not build.git.available:
        return line + ". Git evidence is unavailable, so merges, canon commits and pull requests were not checked."
    if build.git.head:
        line += f" from commit {build.git.head}"
    reasons: dict[str, str] = {
        "canon": "canon commit (archive not committed)",
        "final-pr": "final PR (not merged)",
    }
    pending: list[str] = [reasons.get(g.id, g.label) for g in gates if _is_pending(g)]
    if pending:
        return f"{line}. Not known yet: {', '.join(pending)}. Run the command again after the merge."
    if build.location == "archive":
        return line + ". Nothing was pending."
    return line + ". The build is not archived; run the command again to see changes."


def _attention(build: Build, gates: list[Result], other: list[Task]) -> str:
    items: list[str] = [
        f"<li>{_state(OPEN)} {esc(g.label)}: {_evidence(g.evidence[0])}</li>" for g in gates if g.state == OPEN and not _is_pending(g) and g.evidence
    ]
    items += [f"<li>{_state(OPEN)} {esc(r.name)} is malformed: {esc(r.note)}</li>" for r in build.records if r.status == "malformed"]
    tasks: list[str] = [f"<li>{_state(OPEN)} task: {esc(t.text.split('<!--')[0].strip())}</li>" for t in other]
    items += tasks[:ATTENTION_LIMIT]
    if not items:
        return ""
    hidden: list[str] = tasks[ATTENTION_LIMIT:]
    more: str = f"<details><summary>{len(hidden)} more</summary><ul>{''.join(hidden)}</ul></details>" if hidden else ""
    return f"<h2>Needs attention</h2><ul>{''.join(items)}</ul>{more}"


def _href(target: Path, output: Path) -> str:
    relative: str = os.path.relpath(target.resolve(), output.resolve().parent)
    return quote(relative.replace(os.sep, "/"), errors="replace")


def _stage_item(stage: Result) -> str:
    notes: list[str] = [_evidence(e) for e in stage.evidence[:2]]
    if not notes and stage.state == NO_RECORD:
        notes = ["No clear record"]
    detail: str = "".join(f'<br><span class="dim">{note}</span>' for note in notes)
    return f"<li>{_state(stage.state)}<br>{esc(stage.label)}{detail}</li>"


def render(build: Build, gates: list[Result], stages: list[Result], output: Path) -> str:
    """The page as HTML. Every value taken from a file or git is escaped here."""
    other: list[Task] = _other_tasks(build, gates)
    flow: str = "".join(_stage_item(stage) for stage in stages)
    rows: str = "".join(f'<tr><td>{_state(g.state)}</td><th scope="row">{esc(g.label)}</th><td>{_evidence_cell(g.evidence)}</td></tr>' for g in gates)
    documents: str = " | ".join(
        f'<a href="{esc(_href(build.folder / name, output))}">{esc(label)}</a>' for name, label in DOCUMENTS if (build.folder / name).is_file()
    )
    records: str = "".join(f"<li>{esc(r.name)}: {esc(r.status)}{f' ({esc(r.note)})' if r.note else ''}</li>" for r in build.records)
    about: str = build.summary or build.intent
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
<h1>{esc(build.name)} <span class="dim">{esc(KINDS[build.kind])}</span></h1>
{f'<p class="dim">{esc(about)}</p>' if about else ""}
{_status_line(build, gates, stages, len(other))}
<p class="dim">{esc(_generated_line(build, gates, datetime.now(UTC)))}</p>
{_attention(build, gates, other)}
<h2>Flow</h2>
<ol class="flow">{flow}</ol>
<h2>Gates</h2>
<table>
<thead><tr><th scope="col">State</th><th scope="col">Gate</th><th scope="col">Evidence</th></tr></thead>
<tbody>{rows}</tbody>
</table>
<h2>Documents</h2>
<p>{documents or "No documents found."}</p>
<details><summary>Records used</summary><ul>{records}</ul></details>
</body>
</html>
"""


def _shown(path: Path) -> str:
    cwd: Path = Path.cwd()
    return str(path.relative_to(cwd)) if path.is_relative_to(cwd) else str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the HTML build report for one initiative, tweak or bug.")
    parser.add_argument("initiative", help="Initiative name, or a full archive folder name")
    parser.add_argument("--output", default=None, help="Output path (default: report.html in the initiative folder)")
    args: argparse.Namespace = parser.parse_args()

    build: Build | None = load(args.initiative, get_project_root())
    if build is None:
        print(f"[ERR]  No draft, active or archived initiative named '{args.initiative}'.")
        return 1
    output: Path = Path(args.output) if args.output else build.folder / "report.html"
    gates: list[Result] = evaluate_gates(build)
    page: str = render(build, gates, evaluate_stages(build, gates), output)
    try:
        output.write_text(page, encoding="utf-8", errors="replace")
    except OSError as error:
        print(f"[ERR]  Could not write {_shown(output)}: {error.strerror}")
        return 1
    print(f"Generated: {_shown(output)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
