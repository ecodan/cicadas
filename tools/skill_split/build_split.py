# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Build the split SKILL.md from the frozen baseline and the approved plan.

Stage "copy" (partition 2): writes operations/ and reference/ as verbatim copies
of the baseline blocks. SKILL.md is left alone, so the core still holds every line.

Stage "core" (partition 3): also rewrites SKILL.md to the core, applies the
approved edits (changes C1 to C3, merges, removals R1 to R3 and R5), adds the new
routing lines, and writes the reworded-rules record.

Every baseline line gets one ledger entry. Usage:
  python3 tools/skill_split/build_split.py --stage copy|shrink|core
"""

import argparse
import json
from pathlib import Path

REPO: Path = Path(__file__).resolve().parents[2]
BASELINE: Path = REPO / "tests" / "fixtures" / "skill-split-origin-SKILL.md"
LEDGER: Path = REPO / "tests" / "fixtures" / "skill-split-ledger.json"
REWORDED: Path = REPO / "tests" / "fixtures" / "skill-split-reworded.md"
CORE: str = "src/cicadas/SKILL.md"
# Approval ids for every change, merge and removal. Each one maps to an owner decision.
APPROVALS: dict[str, str] = {
    "C1": "owner approved changes C1 to C4 (2026-12-29, yes to all)",
    "C2": "owner approved changes C1 to C4 (2026-12-29, yes to all)",
    "C3": "owner approved changes C1 to C4 (2026-12-29, yes to all)",
    "C4": "owner approved changes C1 to C4 (2026-12-29, yes to all)",
    "SPLIT": "owner approved the split and the routing layout (2026-12-29, yes to all)",
    "R1": "owner approved removal R1 (2026-12-29)",
    "R2": "owner approved removal R2 (2026-12-29)",
    "R3": "owner approved removal R3 (2026-12-29)",
    "R5": "owner approved removal R5 (2026-12-29)",
}
FILES: dict[str, str] = {
    "start": "src/cicadas/operations/start.md",
    "feature": "src/cicadas/operations/feature.md",
    "completion": "src/cicadas/operations/completion.md",
    "tweak": "src/cicadas/operations/tweak-fix.md",
    "handoff": "src/cicadas/operations/handoff.md",
    "events": "src/cicadas/operations/events.md",
    "ref": "src/cicadas/reference/cli.md",
}
CORE_KEY: str = "core"

# Heading text (with its #s) -> destination key. Anything not listed inherits its
# parent heading's destination, and top-level lines stay in the core.
HEADING_DEST: dict[str, str] = {
    "## Directory Structure": "ref",
    "### Outer Loop — Initiative Lifecycle": CORE_KEY,
    "### Inner Loop — Daily Coding": CORE_KEY,
    "### Branch Hierarchy": CORE_KEY,
    "### Bootstrap (Legacy Migration)": "start",
    "### Emergence (Drafting Specs)": "start",
    "### Context Reset Rules": "handoff",
    "### Directive Handoff Checkpoints": "handoff",
    "### Kickoff (Initiative Start)": "start",
    "### Start a Feature Branch (Registered)": "feature",
    "### Before Opening a PR": "feature",
    "### Complete a Feature Branch": "feature",
    "### Complete an Initiative": "completion",
    "### Resuming Mid-Initiative": "handoff",
    "### Check Status & Signals": "events",
    "### Broadcast: Signal": "events",
    "### Prune / Rollback": "start",
    "### Lightweight Paths (Bug Fixes & Tweaks)": "tweak",
    "### Deprecated: Skill Authoring": CORE_KEY,
    "### Event Log": "events",
    "### Semantic Intent Check": "feature",
    "### Reflect": "feature",
    "### Amend a Spec": "feature",
    "### Final Check": "completion",
    "### Signal Assessment": "events",
    "### Code Review": "feature",
    "### Bootstrap (Agent Operation)": "start",
    "## Builder Commands": "ref",
    "## CLI Quick Reference": "ref",
    "### Scripts (Deterministic)": "ref",
    "### Agent Operations (LLM)": "ref",
    "## Templates": "ref",
}

FRONT_MATTER: dict[str, str] = {
    "start": "Read when starting an initiative (emergence and kickoff), bootstrapping a legacy repo, or rolling back with prune.",
    "feature": "Read when starting a feature branch, working a partition, reflecting, amending a spec, reviewing code, or opening a PR.",
    "completion": "Read when completing an initiative: final check, canon, archive, report, merge and cleanup.",
    "tweak": "Read when a change is a bug fix or a tweak (the lightweight path), or when it grows into an initiative.",
    "handoff": "Read at a directive checkpoint, after a context reset, when resuming mid-initiative, or as a subagent starting from a handoff.",
    "events": "Read when checking status or signals, broadcasting a signal, reading or writing the event log, or assessing signal impact.",
    "ref": "Read for the exact CLI command, a builder command alias, or the list of templates.",
}

ROUTING: list[str] = [
    "",
    "Read the file for the activity you are doing. The hard stops and guardrails in this file apply on every path.",
    "",
    "| Activity | Read first |",
    "|---|---|",
    "| Start an initiative, emergence, kickoff, bootstrap, prune | `{cicadas-dir}/operations/start.md` |",
    "| Feature branch, partition work, Reflect, amendments, code review, Open PR, complete a feature | `{cicadas-dir}/operations/feature.md` |",
    "| Complete an initiative: final check, canon, archive, report, merge | `{cicadas-dir}/operations/completion.md` |",
    "| Bug fix or tweak (lightweight path) | `{cicadas-dir}/operations/tweak-fix.md` |",
    "| Directive checkpoint, context reset, resuming, subagent handoff | `{cicadas-dir}/operations/handoff.md` |",
    "| Status, signals, event log | `{cicadas-dir}/operations/events.md` |",
    "| Exact CLI command, builder command aliases, templates | `{cicadas-dir}/reference/cli.md` |",
    "",
    "Always, whichever file you open:",
    "- At each of the four directive checkpoints, write `handoff.md` (`{cicadas-dir}/operations/handoff.md`).",
    "- Treat prior conversation as non-authoritative after a reset: reload `canon/summary.md`, the spec front matter and the indexed sections.",
    "- Start the kickoff only after the Builder approves the drafts.",
    "- When a partition finishes or changes course, pass on only what unfinished partitions need; a departure from the request gets an amendment.",
]

FLOW: list[str] = [
    "",
    "An initiative runs: emergence and kickoff (`{cicadas-dir}/operations/start.md`); then a registered feature branch per partition in `approach.md`, each with task branches (`{cicadas-dir}/operations/feature.md`); then, on the initiative branch, the final check, canon, archive, report and one PR to the default branch (`{cicadas-dir}/operations/completion.md`). A bug fix or tweak forks from the default branch (`{cicadas-dir}/operations/tweak-fix.md`). The Open PR stop in Guardrail 7 applies on every path.",
]

REVIEW_LINE: str = "Before the PR, the code review and the security review must have passed or been recorded as skipped with a reason (Guardrail 5)."

# Approved edits (stage core). Keys are baseline line numbers; each one is checked
# against the expected start of the line so a renumbered baseline fails loudly.
EDITS: list[dict] = [
    {"line": 122, "expect": "4. When the next task", "action": "merge", "change_id": "C4", "into": 0, "into_expect": "7. **Pause at `Open PR` Tasks**", "note": "C4: duplicate of Guardrail 7"},
    {"line": 16, "expect": "- **Specs travel one way**", "action": "merge", "change_id": "C3", "into": 0, "into_expect": "5. **Specs Travel One Way**", "note": "C3: duplicate of Guardrail 5"},
    {"line": 547, "expect": "**Action**: The Agent evaluates whether a change affects peer branches", "action": "change", "change_id": "C1",
     "to": "**Action**: The Agent evaluates whether a change affects peer branches and runs `signalboard.py` autonomously if needed.",
     "note": "C1: drift fix, script is signalboard.py"},
]
REMOVE_BLOCKS: list[tuple[str, str, str]] = [
    ("R1", "## Directory Structure", "ref"),
    ("R2", "### Deprecated: Skill Authoring", CORE_KEY),
    ("R3", "### Agent Operations (LLM)", "ref"),
    ("R5", "### Outer Loop — Initiative Lifecycle", CORE_KEY),
    ("R5", "### Inner Loop — Daily Coding", CORE_KEY),
]
LIGHTWEIGHT_ANCHOR: str = "8. **Open PR** (first see **Before Opening a PR**)"


def assign(lines: list[str]) -> list[str]:
    """Destination key for every baseline line (1-based line n uses index n-1)."""
    dests: list[str] = []
    stack: list[tuple[int, str]] = []
    seen: dict[str, int] = {}
    for line in lines:
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            while stack and stack[-1][0] >= level:
                stack.pop()
            key = HEADING_DEST.get(line)
            if key is None:
                key = stack[-1][1] if stack else CORE_KEY
            seen[line] = seen.get(line, 0) + 1
            stack.append((level, key))
            dests.append(key)
        else:
            dests.append(stack[-1][1] if stack else CORE_KEY)
    return dests


AGENT_OPS_NOTE: str = "The operation details are in the files named in the routing table above; Reflect and the other agent operations are there."


def cell(text: str) -> str:
    """One Markdown table cell: full text, with pipes escaped so the row stays one row."""
    return text.replace("|", "\\|")


def path_for(key: str) -> str:
    return CORE if key == CORE_KEY else FILES[key]


def removal_of(lines: list[str]) -> dict[int, str]:
    """Baseline line number -> removal id, for the approved removal blocks."""
    out: dict[int, str] = {}
    for rid, heading, _ in REMOVE_BLOCKS:
        idx = next(i for i, l in enumerate(lines) if l == heading)
        level = len(heading) - len(heading.lstrip("#"))
        end = idx + 1
        while end < len(lines) and not (lines[end].startswith("#") and len(lines[end]) - len(lines[end].lstrip("#")) <= level):
            end += 1
        for n in range(idx + 1, end + 1):
            if lines[n - 1].strip():
                out[n] = rid
    return out


TITLE: dict[str, str] = {
    "start": "Start an initiative", "feature": "Feature branches and PRs", "completion": "Completing an initiative",
    "tweak": "Tweaks and fixes", "handoff": "Handoffs and resuming", "events": "Signals and events", "ref": "CLI reference",
}


def front_matter(key: str) -> str:
    summary = f"{TITLE[key]}: the procedure, moved verbatim from SKILL.md."
    return f"---\nsummary: \"{summary}\"\nread_when: \"{FRONT_MATTER[key]}\"\n---\n\n"


def collapse(lines: list[str]) -> list[str]:
    """Drop blank lines that follow another blank line (left behind by removed blocks)."""
    out: list[str] = []
    for line in lines:
        if line.strip() == "" and out and out[-1].strip() == "":
            continue
        out.append(line)
    return out


def build(stage: str) -> None:
    final: bool = stage == "core"  # approved wording changes and removals
    split: bool = stage in ("shrink", "core")  # the verbatim move and the routing
    lines: list[str] = BASELINE.read_text(encoding="utf-8").splitlines()
    dests: list[str] = assign(lines)
    entries: list[dict] = []
    reworded: list[str] = []

    edits_by_line: dict[int, dict] = {}
    if final:
        for e in EDITS:
            matches = [i + 1 for i, l in enumerate(lines) if l.startswith(e["expect"])]
            assert len(matches) == 1, (e["expect"], matches)
            e["line"] = matches[0]
            edits_by_line[matches[0]] = e
        # the 'into' guardrails are resolved by text, so the ledger can name them
        for e in EDITS:
            if "into_expect" in e:
                matches = [i + 1 for i, l in enumerate(lines) if l.startswith(e["into_expect"])]
                assert len(matches) == 1, e["into_expect"]
                e["into"] = matches[0]
    removed: dict[int, str] = removal_of(lines) if final else {}

    ops_lines: dict[str, list[str]] = {k: [] for k in FILES}
    core_lines: list[str] = []
    inserts_after: dict[int, list[str]] = {}
    if split:
        def line_of(prefix: str) -> int:
            hits = [i + 1 for i, l in enumerate(lines) if l.startswith(prefix)]
            assert len(hits) == 1, (prefix, hits)
            return hits[0]
        inserts_after[line_of("## Process")] = FLOW
        inserts_after[line_of("## Operations")] = ROUTING
        inserts_after[line_of("## Agent Operations (LLM)")] = ["", AGENT_OPS_NOTE]
    light = [i + 1 for i, l in enumerate(lines) if l.startswith(LIGHTWEIGHT_ANCHOR)]
    assert len(light) == 1
    light_insert_line = light[0]
    inserted: list[dict] = []

    for n, text in enumerate(lines, start=1):
        key = dests[n - 1]
        dest = path_for(key)
        if text.strip():
            entry: dict = {"line": n, "text": text, "disposition": "keep", "dest": dest}
            if final and n in edits_by_line:
                e = edits_by_line[n]
                if e["action"] == "merge":
                    target_text: str = lines[e["into"] - 1]
                    entry = {"line": n, "text": text, "disposition": "merge", "into": e["into"], "merge_id": e["change_id"],
                             "to": target_text, "approved": True, "note": e["note"]}
                    reworded.append(f"| {n} | merged into line {e['into']} ({e['note']}) | {cell(text)} | kept as line {e['into']}: {cell(target_text)} |")
                else:
                    entry = {"line": n, "text": text, "disposition": "change", "dest": dest, "change_id": e["change_id"],
                             "to": e["to"], "approved": True, "note": e["note"]}
                    reworded.append(f"| {n} | {e['note']} | {cell(text)} | {cell(e['to'])} |")
            elif final and n in removed:
                entry = {"line": n, "text": text, "disposition": "remove", "removal_id": removed[n], "approved": True}
                reworded.append(f"| {n} | {removed[n]} removed | {text[:110]} | (none) |")
            entries.append(entry)
        if final and n in removed:
            continue
        if final and n in edits_by_line and edits_by_line[n]["action"] == "merge":
            pass
        elif final and n in edits_by_line and edits_by_line[n]["action"] == "change":
            ops_lines[key].append(edits_by_line[n]["to"]) if key != CORE_KEY else core_lines.append(edits_by_line[n]["to"])
        elif key == CORE_KEY:
            core_lines.append(text)
        else:
            ops_lines[key].append(text)
        if split and key == CORE_KEY and n in inserts_after:
            core_lines.extend(inserts_after[n])
            inserted.append({"change_id": "SPLIT", "approved": True, "dest": CORE, "lines": inserts_after[n]})
        if final and n == light_insert_line:
            ops_lines["tweak"].append(REVIEW_LINE)
            inserted.append({"change_id": "C2", "approved": True, "dest": FILES["tweak"], "lines": [REVIEW_LINE]})
    for e in entries:
        if e["disposition"] == "keep" and final:
            pass

    # Write operation files and the reference file (both stages).
    for key, rel in FILES.items():
        path = REPO / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        body = "\n".join(collapse(ops_lines[key])).strip("\n")
        path.write_text(front_matter(key) + body + "\n", encoding="utf-8")
    for key, rel in FILES.items():  # each generated front matter block is an approved insert
        inserted.append({"change_id": "SPLIT", "approved": True, "dest": rel, "lines": front_matter(key).splitlines()})
    if split:
        (REPO / CORE).write_text("\n".join(collapse(core_lines)).strip("\n") + "\n", encoding="utf-8")

    doc = {"baseline": "tests/fixtures/skill-split-origin-SKILL.md", "stage": stage, "approvals": APPROVALS,
           "entries": entries, "inserts": inserted}
    LEDGER.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if final:
        header = ["# Reworded rules and removals", "", "Generated by tools/skill_split/build_split.py from the approved plan.",
                  "Every row is a baseline line that changed, merged or was removed. Lines not in this list are kept verbatim.",
                  "Routing and flow lines added to the core are new text, not baseline lines; they are listed here too.", "",
                  "| Baseline line | Disposition | Old text (removals: first 110 chars) | New text or destination |", "|---|---|---|---|"]
        added = [f"| new | added to core, see the block below | (none) | (new text) |"]
        added.append("")
        added.append("New text in the core (not baseline lines), exactly as written:")
        added.append("")
        added.append("```markdown")
        added.extend(line for line in ROUTING + FLOW if line.strip())
        added.append("```")
        added.append(f"| new | added to core under the Agent Operations (LLM) heading | (none) | {cell(AGENT_OPS_NOTE)} |")
        added.append(f"| new | C2: added to tweak-fix after the step 8 line | (none) | {cell(REVIEW_LINE)} |")
        REWORDED.write_text("\n".join(header + reworded + added) + "\n", encoding="utf-8")
    print(f"stage={stage} entries={len(entries)} keep={sum(e['disposition']=='keep' for e in entries)} "
          f"change={sum(e['disposition']=='change' for e in entries)} merge={sum(e['disposition']=='merge' for e in entries)} "
          f"remove={sum(e['disposition']=='remove' for e in entries)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("copy", "shrink", "core"), required=True)
    build(parser.parse_args().stage)


if __name__ == "__main__":
    main()
