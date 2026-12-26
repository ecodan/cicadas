# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Save what happened during a build, so `cicadas.py report` can show it.

    cicadas.py record tests|qa NAME [--junit P] [--coverage P] [-- COMMAND ...]
    cicadas.py record review NAME --kind code|security|requirements --verdict pass|notes|block
                                  --by self|separate --model MODEL [--findings FILE] [--met N --of M]
    cicadas.py record skip NAME --kind tests|qa|code|security|requirements --reason TEXT
    cicadas.py record pr NAME URL

`tests` and `qa` run the command (or the one in `.cicadas/config.json` under
`checks.tests` / `checks.qa`) and save the result with the commit it ran on.
Records are appended to `checks.jsonl` in the build's folder. The worktree log
lives in the shared git directory, so writing it never dirties a checkout.

Exit codes: 0 recorded, 1 recorded but the command failed, or nothing recorded.
"""

import argparse
import json
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

from utils import get_default_branch, get_project_root, load_config
from worktrees import common_git_dir

CHECKS_FILE: str = "checks.jsonl"
WORKTREE_LOG: str = "cicadas-worktrees.jsonl"
RUN_KINDS: tuple[str, ...] = ("tests", "qa")
REVIEW_KINDS: tuple[str, ...] = ("code", "security", "requirements")
FINDINGS_LIMIT: int = 20_000
CODE_ONLY: tuple[str, ...] = (".", ":(exclude).cicadas")


def _git(root: Path, *args: str) -> str | None:
    try:
        res: subprocess.CompletedProcess[bytes] = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.decode("utf-8", errors="replace").strip()


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _append(path: Path, record: dict) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, separators=(",", ":")) + "\n")


def read_lines(path: Path) -> list[dict]:
    """The object lines of a JSON-lines file; unreadable lines are skipped."""
    try:
        text: str = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found: list[dict] = []
    for line in text.split("\n"):
        try:
            item: object = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(item, dict):
            found.append(item)
    return found


# ── Worktree log ─────────────────────────────────────────────────────────────


def log_worktree(root: Path, action: str, path: Path, branch: str | None) -> None:
    """Note that Cicadas created or removed a worktree. Never fails the caller."""
    try:
        common: Path | None = common_git_dir(root)
        if common:
            _append(common / WORKTREE_LOG, {"timestamp": _now(), "action": action, "path": str(path), "branch": branch})
    except OSError:
        pass


def read_worktree_log(root: Path) -> list[dict]:
    common: Path | None = common_git_dir(root)
    return read_lines(common / WORKTREE_LOG) if common else []


# ── Result files ─────────────────────────────────────────────────────────────


def parse_junit(path: Path) -> dict:
    """Counts and failing test names from a JUnit XML file."""
    cases: list[ET.Element] = list(ET.parse(path).getroot().iter("testcase"))
    failed: list[str] = [
        f"{c.get('classname', '')}.{c.get('name', '')}".strip(".")
        for c in cases
        if c.find("failure") is not None or c.find("error") is not None
    ]
    skipped: int = sum(c.find("skipped") is not None for c in cases)
    return {"total": len(cases), "passed": len(cases) - len(failed) - skipped, "failed": len(failed), "skipped": skipped, "failures": failed[:50]}


def parse_coverage(path: Path) -> tuple[dict[str, dict[int, int]], list[str]]:
    """({file: {line: hits}}, source folders) from Cobertura XML or LCOV."""
    files: dict[str, dict[int, int]] = {}
    with open(path, encoding="utf-8", errors="replace") as handle:
        head: str = handle.read(200).lstrip()
    if head.startswith("<"):
        tree: ET.Element = ET.parse(path).getroot()
        sources: list[str] = [s.text.strip() for s in tree.iter("source") if s.text]
        for cls in tree.iter("class"):
            lines: dict[int, int] = files.setdefault(cls.get("filename", ""), {})
            for line in cls.iter("line"):
                number: int = int(line.get("number", "0"))
                lines[number] = max(lines.get(number, 0), int(line.get("hits", "0")))
        return files, sources
    current: dict[int, int] | None = None
    for row in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if row.startswith("SF:"):
            current = files.setdefault(row[3:].strip(), {})
        elif row.startswith("DA:") and current is not None:
            number_text, _, rest = row[3:].partition(",")
            number = int(number_text)
            current[number] = max(current.get(number, 0), int(rest.split(",")[0]))
    return files, []


def _repo_path(name: str, sources: list[str], root: Path, tracked: list[str]) -> str | None:
    root = root.resolve()
    for candidate in [Path(name), *(Path(s) / name for s in sources)]:
        full: Path = candidate if candidate.is_absolute() else root / candidate
        if full.is_file() and full.resolve().is_relative_to(root):
            return full.resolve().relative_to(root).as_posix()
    matches: list[str] = [t for t in tracked if t.endswith("/" + name)]
    return matches[0] if len(matches) == 1 else None


def merge_base(root: Path) -> str | None:
    default: str = get_default_branch()
    for ref in (f"origin/{default}", default):
        base: str | None = _git(root, "merge-base", ref, "HEAD")
        if base:
            return base
    return None


def added_lines(root: Path, base: str) -> dict[str, set[int]]:
    """Line numbers added or changed since `base`, per file."""
    diff: str = _git(root, "-c", "core.quotePath=false", "diff", "--unified=0", "--no-renames", "--no-ext-diff", base, "--", *CODE_ONLY) or ""
    added: dict[str, set[int]] = {}
    current: str | None = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@") and current:
            start, _, count = line.split("+", 1)[1].split(" ", 1)[0].partition(",")
            added.setdefault(current, set()).update(range(int(start), int(start) + int(count or "1")))
    return added


def summarise_coverage(path: Path, root: Path) -> dict:
    """Coverage of all measured lines, and of the lines this branch added."""
    files, sources = parse_coverage(path)
    tracked: list[str] = (_git(root, "ls-files") or "").splitlines()
    measured: dict[str, dict[int, int]] = {}
    for name, lines in files.items():
        relative: str | None = _repo_path(name, sources, root, tracked)
        if relative:
            measured[relative] = lines
    total: int = sum(len(v) for v in measured.values())
    hit: int = sum(1 for v in measured.values() for h in v.values() if h)
    result: dict = {"total_pct": round(100 * hit / total) if total else None, "new_pct": None, "new_lines": 0, "missed": {}, "unmeasured": []}
    base: str | None = merge_base(root)
    if not base:
        return result
    suffixes: set[str] = {Path(name).suffix for name in measured}
    new_total: int = 0
    new_hit: int = 0
    for name, lines in added_lines(root, base).items():
        if name not in measured:
            if Path(name).suffix in suffixes and not Path(name).name.startswith("test_") and "tests/" not in name:
                result["unmeasured"].append(name)
            continue
        counted: list[int] = sorted(lines & measured[name].keys())
        missed: list[int] = [n for n in counted if not measured[name][n]]
        new_total += len(counted)
        new_hit += len(counted) - len(missed)
        if missed:
            result["missed"][name] = missed
    result["new_lines"] = new_total
    result["new_pct"] = round(100 * new_hit / new_total) if new_total else None
    return result


# ── Recording ────────────────────────────────────────────────────────────────


def _stamp(root: Path) -> dict:
    return {
        "timestamp": _now(),
        "commit": _git(root, "rev-parse", "HEAD"),
        "dirty": bool(_git(root, "status", "--porcelain", "--", *CODE_ONLY)),
    }


def run_check(kind: str, folder: Path, root: Path, command: list[str], junit: str | None, coverage: str | None) -> int:
    configured: object = (load_config().get("checks") or {}).get(kind) or {}
    config: dict = configured if isinstance(configured, dict) else {}
    to_run: list[str] | str = command or str(config.get("command") or "")
    if not to_run:
        print(f"[ERR]  No command. Pass one after `--`, or set checks.{kind}.command in .cicadas/config.json.")
        return 1
    junit = junit or config.get("junit")
    coverage = coverage or config.get("coverage")
    started: float = time.time()
    try:
        code: int = subprocess.run(to_run, shell=isinstance(to_run, str), cwd=root).returncode
    except OSError as error:
        print(f"[ERR]  Could not run the command: {error}")
        return 1
    record: dict = {"type": kind, **_stamp(root), "exit_code": code, "command": to_run if isinstance(to_run, str) else " ".join(to_run)}
    for key, name, parse in (("tests", junit, parse_junit), ("coverage", coverage, lambda p: summarise_coverage(p, root))):
        if not name:
            continue
        path: Path = root / name
        # A file left over from an earlier run is not this run's result.
        if not path.is_file() or path.stat().st_mtime < started - 2:
            print(f"[WARN] {name} was not written by this run; {key} detail not recorded.")
            continue
        try:
            record[key] = parse(path)
        except (OSError, ValueError, ET.ParseError) as error:
            print(f"[WARN] Could not read {name}: {error}")
    _append(folder / CHECKS_FILE, record)
    print(f"Recorded {kind}: exit code {code}")
    return 1 if code else 0


def main(argv: list[str] | None = None) -> int:
    args_in: list[str] = list(sys.argv[1:] if argv is None else argv)
    command: list[str] = []
    if "--" in args_in:
        cut: int = args_in.index("--")
        args_in, command = args_in[:cut], args_in[cut + 1 :]

    parser = argparse.ArgumentParser(description="Save a test run, review or link for the build report.")
    subs = parser.add_subparsers(dest="action", required=True)
    for kind in RUN_KINDS:
        sub = subs.add_parser(kind, help=f"Run the {kind} command and save its result")
        sub.add_argument("initiative")
        sub.add_argument("--junit", help="JUnit XML file the command writes")
        sub.add_argument("--coverage", help="Cobertura XML or LCOV file the command writes")
    review = subs.add_parser("review", help="Save the result of a review")
    review.add_argument("initiative")
    review.add_argument("--kind", required=True, choices=REVIEW_KINDS)
    review.add_argument("--verdict", required=True, choices=("pass", "notes", "block"))
    review.add_argument("--by", required=True, choices=("self", "separate"), help="self: the author of the work reviewed it")
    review.add_argument("--model", required=True, help="Model that did the review, as it reports itself")
    review.add_argument("--findings", help="Text or Markdown file with the findings")
    review.add_argument("--met", type=int, help="Requirements met")
    review.add_argument("--of", type=int, dest="total", help="Requirements checked")
    skip = subs.add_parser("skip", help="Save that a check was deliberately not run")
    skip.add_argument("initiative")
    skip.add_argument("--kind", required=True, choices=(*RUN_KINDS, *REVIEW_KINDS))
    skip.add_argument("--reason", required=True)
    link = subs.add_parser("pr", help="Save the pull request address")
    link.add_argument("initiative")
    link.add_argument("url")
    args: argparse.Namespace = parser.parse_args(args_in)

    # Imported here: report_evidence imports the report's rules, which most callers do not need.
    from report_evidence import find_folder

    root: Path = get_project_root()
    folder: Path | None = find_folder(args.initiative, root)
    if folder is None:
        print(f"[ERR]  No draft, active or archived initiative named '{args.initiative}'.")
        return 1

    if args.action in RUN_KINDS:
        return run_check(args.action, folder, root, command, args.junit, args.coverage)
    if args.action == "review":
        record: dict = {"type": "review", "kind": args.kind, "verdict": args.verdict, "by": args.by, "model": args.model, **_stamp(root)}
        if args.findings:
            try:
                record["findings"] = Path(args.findings).read_text(encoding="utf-8", errors="replace")[:FINDINGS_LIMIT]
            except OSError as error:
                print(f"[ERR]  Could not read {args.findings}: {error.strerror}")
                return 1
        if args.met is not None and args.total is not None:
            record.update(met=args.met, of=args.total)
    elif args.action == "skip":
        record = {"type": "skip", "kind": args.kind, "reason": args.reason, **_stamp(root)}
    else:
        if not args.url.startswith("https://"):
            print("[ERR]  The pull request address must start with https://")
            return 1
        record = {"type": "pr", "url": args.url, "timestamp": _now()}
    _append(folder / CHECKS_FILE, record)
    print(f"Recorded {args.action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
