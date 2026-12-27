# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Save what happened during a build, so `cicadas.py report` can show it.

    cicadas.py record tests|qa NAME [--junit P] [--coverage P] [-- COMMAND ...]
    cicadas.py record review NAME --kind code|security|requirements --verdict pass|notes|block
                                  --by self|separate --model MODEL [--findings FILE] [--met N --of M]
    cicadas.py record review NAME --kind requirements ... --changes FILE.json --builder-model MODEL
    cicadas.py record skip NAME --kind tests|qa|code|security|requirements --reason TEXT
    cicadas.py record pr NAME URL

`tests` and `qa` run the command (or the one in `.cicadas/config.json` under
`checks.tests` / `checks.qa`) and save the result with the commit it ran on.
Records are appended to `checks.jsonl` in the build's folder. The worktree log
lives in the shared git directory, so writing it never dirties a checkout.

Code and security findings are written to `reviews/` in that folder, which git ignores; the record holds only
the verdict. `--changes` is the final check: a result for every requirement, a judgment of
every amendment and the differences nobody recorded. See emergence/final-check.md.

Exit codes: 0 recorded, 1 recorded but the command failed, or nothing recorded.
"""

import argparse
import errno
import hashlib
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from amendments import EFFECTS
from utils import ensure_ignore_rules, get_default_branch, get_project_root, load_config, shorten_home
from worktrees import common_git_dir

CHECKS_FILE: str = "checks.jsonl"
WORKTREE_LOG: str = "cicadas-worktrees.jsonl"
RUN_KINDS: tuple[str, ...] = ("tests", "qa")
REVIEW_KINDS: tuple[str, ...] = ("code", "security", "requirements")
FINDINGS_LIMIT: int = 20_000
RESULTS: tuple[str, ...] = ("met", "amended", "not met")
VIEWS: tuple[str, ...] = ("reasonable", "questionable", "written after the code")
SCOPES: tuple[str, ...] = ("request", "design")
CODE_ONLY: tuple[str, ...] = (".", ":(exclude).cicadas")
GATE_KINDS: tuple[str, ...] = ("code", "security")  # the reviews whose `block` stops a PR
VERDICTS: tuple[str, ...] = ("pass", "notes", "block")  # anything else is not a verdict and lifts nothing

# Order matters: match longest string first so "PASS WITH NOTES" beats "PASS"
_VERDICT_PATTERN: re.Pattern[str] = re.compile(r"\*\*Verdict:\s*(PASS WITH NOTES|BLOCK|PASS)\*\*")


def parse_verdict(text: str) -> str | None:
    """Return the verdict string from review.md content, or None if not found."""
    m: re.Match[str] | None = _VERDICT_PATTERN.search(text)
    return m.group(1) if m else None


def _git(root: Path, *args: str) -> str | None:
    try:
        res: subprocess.CompletedProcess[bytes] = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.decode("utf-8", errors="replace").strip()


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _append(path: Path, record: dict) -> None:
    if path.name == CHECKS_FILE:  # committed; the worktree log lives in git's own folder and is read back as paths
        record = shorten_home(record)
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


# ── Verdicts ─────────────────────────────────────────────────────────────────


def latest_verdicts(records: list[dict]) -> dict[tuple[str, str], dict]:
    """The latest code and security review by timestamp for each (branch, kind). Old records have the branch ''."""
    found: dict[tuple[str, str], dict] = {}
    for record in sorted(records, key=lambda r: str(r.get("timestamp") or "")):
        kind: object = record.get("kind")
        if record.get("type") != "review" or kind not in GATE_KINDS or record.get("verdict") not in VERDICTS:
            continue
        branch: object = record.get("branch")
        found[(branch if isinstance(branch, str) else "", str(kind))] = record
    return found


def open_blocks(records: list[dict], branch: str, kind: str) -> list[dict]:
    """Every `block` of one kind on a branch since its last recorded pass: a later block does not replace them."""
    found: list[dict] = []
    for record in sorted(records, key=lambda r: str(r.get("timestamp") or "")):
        saved: object = record.get("branch")  # old records have no branch at all
        if record.get("type") != "review" or record.get("kind") != kind or (saved if isinstance(saved, str) else "") != branch:
            continue
        if record.get("verdict") == "block":
            found.append(record)
        elif record.get("verdict") in VERDICTS:
            found = []
    return found


def findings_path(folder: Path, branch: str, kind: str) -> Path:
    """Where the latest findings of one review are kept. The folder is ignored by git.

    The branch name is percent-encoded, so two branches never share a file. A name too long for a file name is
    cut and given a hash of the whole.
    """
    name: str = quote(branch, safe="") or "no-branch"
    if len(name) > 150:
        name = f"{name[:100]}-{hashlib.sha256(branch.encode('utf-8', errors='surrogateescape')).hexdigest()[:16]}"
    return folder / "reviews" / f"{name}-{kind}.md"


def _linked(path: Path) -> bool:
    """A committed link could send a write, or a read, anywhere."""
    return path.is_symlink() or path.parent.is_symlink()


def _marker(record: dict) -> str:
    """The first line of a findings file, saying which record it belongs to."""
    return f"<!-- review {record.get('timestamp')} -->\n"


def save_findings(folder: Path, record: dict, text: str | None) -> None:
    """Write the findings of a code or security record, or remove an earlier review's. Raises OSError."""
    target: Path = findings_path(folder, str(record.get("branch") or ""), str(record.get("kind")))
    if _linked(target):
        raise OSError(errno.ELOOP, "it is a link")
    if text is None:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(exist_ok=True)
    target.write_text(_marker(record) + text, encoding="utf-8")


def read_findings(folder: Path, record: dict) -> str:
    """The local findings of this very record, or '' when there are none here."""
    target: Path = findings_path(folder, str(record.get("branch") or ""), str(record.get("kind")))
    try:
        if _linked(target):
            return ""
        text: str = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    marker: str = _marker(record)
    return text[len(marker):][:FINDINGS_LIMIT] if text.startswith(marker) else ""


def _saw(root: Path, review: dict, blocked: dict) -> bool:
    """Whether the commit a review ran on contains the commit that was blocked. False when git cannot tell."""
    commits: list[str] = [str(blocked.get("commit") or ""), str(review.get("commit") or "")]
    if not all(re.fullmatch(r"[0-9a-f]{7,64}", commit) for commit in commits):
        return False
    return _git(root, "merge-base", "--is-ancestor", *commits) is not None


def blocking_reviews(records: list[dict], final_branch: str, root: Path, branch: str | None = None) -> list[dict]:
    """The `block` verdicts still standing, on one branch or (branch None) on every branch of the build.

    A later review of the same kind on that branch lifts one. One on the build's final branch lifts it only if
    the commit it ran on contains the blocked commit: the partition may not have been merged yet. A skip does
    not lift. A block saved with no branch could be about any branch, so it counts on each, and a later review
    of the branch being asked about lifts it too. `root` is any folder of the repository.
    """
    latest: dict[tuple[str, str], dict] = latest_verdicts(records)
    standing: list[dict] = []
    for (name, kind), record in latest.items():
        if record.get("verdict") != "block" or (branch is not None and name not in (branch, "")):
            continue
        lifters: set[str] = {final_branch} | ({branch} if branch is not None and not name else set())
        if any(
            (lift := latest.get((lifter, kind))) is not None
            and lift.get("verdict") != "block"
            and str(lift.get("timestamp") or "") > str(record.get("timestamp") or "")
            and (lifter != final_branch or _saw(root, lift, record))
            for lifter in lifters - {name}
        ):
            continue
        standing.append(record)
    return standing


def unreadable_lines(path: Path) -> int:
    """How many non-empty lines of a JSON-lines file are not an object."""
    try:
        text: str = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    return sum(1 for line in text.split("\n") if line.strip()) - len(read_lines(path))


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


def safe_to_record(folder: Path, root: Path) -> bool:
    """A committed link must not send a record outside the project's state folder."""
    return not (folder / CHECKS_FILE).is_symlink() and folder.resolve().is_relative_to((root / ".cicadas").resolve())


def save_review(folder: Path, root: Path, record: dict, findings: str | None) -> None:
    """Append a review record. Code and security findings go to a local file, never into the record.

    Raises OSError, with nothing recorded, when the findings cannot be saved.
    """
    if not safe_to_record(folder, root):
        raise OSError(errno.ELOOP, f"the build folder or its {CHECKS_FILE} is a link")
    ensure_ignore_rules(root)
    if record["kind"] in GATE_KINDS:  # these findings point at flaws
        save_findings(folder, record, findings)
    elif findings is not None:
        record = {**record, "findings": findings}
    _append(folder / CHECKS_FILE, record)


def _set_base(root: Path, folder: Path, args: argparse.Namespace, record: dict) -> str | None:
    """Save where a hand-recorded review's changes started. Returns why a pass may not be recorded, or None."""
    from review_run import normal_base, unseen_block  # here because review_run imports this module

    branch: str = record["branch"]
    commit: str = record["commit"]
    normal: str | None = normal_base(root, branch, args.initiative, commit)
    base: str | None = normal
    if args.base:
        base = None if args.base.startswith("-") else _git(root, "merge-base", args.base, commit)
        if not base:
            return f"cannot count changes from '{args.base}'"
        if record["verdict"] != "block" and (not normal or normal == commit or _git(root, "merge-base", "--is-ancestor", base, normal) is None):
            return "--base leaves out part of the branch, so this cannot be a pass"
    if base and base != commit:  # a merged branch says nothing about what was looked at
        record["base"] = base
    if record["verdict"] != "block" and unseen_block(root, folder, branch, args.initiative, args.kind, base or commit, commit):
        return "an earlier `block` covers commits this review was not given. Name where its changes started with --base"
    return None


def _stamp(root: Path) -> dict:
    branch: str | None = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    return {
        "branch": "" if branch in (None, "HEAD") else branch,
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


def _field(item: dict, key: str, where: str, allowed: tuple[str, ...] | None = None, default: str | None = None) -> str:
    value: object = item.get(key, default)
    if value is None or not isinstance(value, str) or (not value.strip() and default is None):
        raise ValueError(f"{where} needs '{key}' as text")
    if allowed and value not in allowed:
        raise ValueError(f"{where} has '{key}' = '{value}'; use one of: {', '.join(allowed)}")
    return value


def read_changes(path: Path) -> dict:
    """The final check file, checked and reduced to the known fields. Raises ValueError naming what is wrong."""
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"could not read {path}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold one JSON object")
    unknown: set[str] = set(data) - {"requirements", "amendments", "differences"}
    if unknown:
        raise ValueError(f"{path} has an unknown part '{sorted(unknown)[0]}'")
    parts: dict[str, list[dict]] = {}
    for name in ("requirements", "amendments", "differences"):
        items: object = data.get(name, [])
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError(f"'{name}' must be a list of objects")
        parts[name] = items
    if not parts["requirements"]:
        raise ValueError("'requirements' must list every requirement")
    out: dict = {"requirements": [], "amendments": [], "differences": []}
    for number, item in enumerate(parts["requirements"], 1):
        where: str = f"requirement {number}"
        out["requirements"].append({
            "id": _field(item, "id", where), "result": _field(item, "result", where, RESULTS), "evidence": _field(item, "evidence", where),
        })
    ids: list[str] = [item["id"] for item in out["requirements"]]
    if len(set(ids)) != len(ids):
        raise ValueError(f"requirement '{next(i for i in ids if ids.count(i) > 1)}' is listed twice")
    for number, item in enumerate(parts["amendments"], 1):
        where = f"amendment {number}"
        out["amendments"].append({
            "amendment": _field(item, "amendment", where), "view": _field(item, "view", where, VIEWS),
            "effect": _field(item, "effect", where, EFFECTS), "note": _field(item, "note", where, default=""),
        })
    for number, item in enumerate(parts["differences"], 1):
        where = f"difference {number}"
        out["differences"].append({
            "original": _field(item, "original", where), "built": _field(item, "built", where), "why": _field(item, "why", where, default=""),
            "view": _field(item, "view", where, VIEWS), "scope": _field(item, "scope", where, SCOPES, default="request"),
        })
    return out


def _add_changes(record: dict, args: argparse.Namespace) -> None:
    """Put the final check into the record. Raises ValueError when the options contradict each other."""
    if args.kind != "requirements":
        raise ValueError("--changes goes with --kind requirements")
    if args.met is not None or args.total is not None:
        raise ValueError("--changes already holds the counts; leave out --met and --of")
    if not args.builder_model:
        raise ValueError("--changes needs --builder-model, the model that built the work")
    record.update(read_changes(Path(args.changes)))
    results: list[str] = [item["result"] for item in record["requirements"]]
    if "not met" in results and args.verdict == "pass":
        raise ValueError("a requirement is not met, so the verdict cannot be pass")
    record.update(met=len(results) - results.count("not met"), of=len(results))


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
    review.add_argument(
        "--by", required=True, choices=("self", "separate"),
        help="self: the author of the work reviewed it; separate: an agent that started without the builder's conversation",
    )
    review.add_argument("--model", required=True, help="Model that did the review, as it reports itself")
    review.add_argument("--findings", help="Text or Markdown file with the findings")
    review.add_argument("--met", type=int, help="Requirements met")
    review.add_argument("--of", type=int, dest="total", help="Requirements checked")
    review.add_argument("--changes", help="JSON file with the final check: requirements, amendments, differences")
    review.add_argument("--builder-model", help="Model that built the work, as it reported itself")
    review.add_argument("--branch", help="Branch that was reviewed (default: the one checked out)")
    review.add_argument("--base", help="Code and security: where the reviewed changes started, if not where the branch did")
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
    if args.action in ("review", "skip") and args.kind in GATE_KINDS:  # where the gate will look: not a same-named draft
        folder = find_folder(args.initiative, root, drafts=False) or folder
    if folder is None:
        print(f"[ERR]  No draft, active or archived initiative named '{args.initiative}'.")
        return 1

    if not safe_to_record(folder, root):  # before anything is run or written
        print(f"[ERR]  Nothing recorded: {folder.name} or its {CHECKS_FILE} is a link.")
        return 1

    if args.action in RUN_KINDS:
        return run_check(args.action, folder, root, command, args.junit, args.coverage)
    if args.action == "review":
        record: dict = {"type": "review", "kind": args.kind, "verdict": args.verdict, "by": args.by, "model": args.model, **_stamp(root)}
        findings: str | None = None
        if args.findings:
            try:
                findings = Path(args.findings).read_text(encoding="utf-8", errors="replace")[:FINDINGS_LIMIT]
            except OSError as error:
                print(f"[ERR]  Could not read {args.findings}: {error.strerror}")
                return 1
        if args.met is not None and args.total is not None:
            record.update(met=args.met, of=args.total)
        if args.builder_model:
            record["builder_model"] = args.builder_model
        if args.branch:
            # an exact name from the list: rev-parse would also take expressions and, on some disks, another case
            branches: list[str] = (_git(root, "for-each-ref", "--format=%(refname:strip=2)", "refs/heads/") or "").splitlines()
            if args.branch not in branches:
                print(f"[ERR]  Nothing recorded: there is no local branch '{args.branch}'.")
                return 1
            if not record["branch"]:  # detached: what is checked out is what was reviewed, so keep its commit
                if _git(root, "merge-base", "--is-ancestor", "HEAD", f"refs/heads/{args.branch}") is None:
                    print(f"[ERR]  Nothing recorded: the commit checked out here is not on '{args.branch}'.")
                    return 1
                record["branch"] = args.branch
            elif args.branch != record["branch"]:  # another branch is checked out, so this commit and its changes are not the reviewed ones
                record.update(branch=args.branch, commit=_git(root, "rev-parse", f"refs/heads/{args.branch}"), dirty=False)
        elif args.kind in GATE_KINDS and _git(root, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD":
            print("[ERR]  Nothing recorded: HEAD is detached, so the reviewed branch is unknown. Pass --branch.")
            return 1
        if args.kind in GATE_KINDS and record["branch"] and record["commit"]:
            refused: str | None = _set_base(root, folder, args, record)
            if refused:
                print(f"[ERR]  Nothing recorded: {refused}.")
                return 1
        if args.changes:
            try:
                _add_changes(record, args)
            except ValueError as error:
                print(f"[ERR]  Nothing recorded: {error}.")
                return 1
    elif args.action == "skip":
        record = {"type": "skip", "kind": args.kind, "reason": args.reason, **_stamp(root)}
    else:
        if not args.url.startswith("https://"):
            print("[ERR]  The pull request address must start with https://")
            return 1
        record = {"type": "pr", "url": args.url, "timestamp": _now()}
    if args.action == "review":
        try:
            save_review(folder, root, record, findings)
        except OSError as error:
            print(f"[ERR]  Nothing recorded: could not save the review in {folder.name}: {error.strerror}")
            return 1
    else:
        _append(folder / CHECKS_FILE, record)
    shown: bool = args.action == "review" and args.kind in GATE_KINDS and bool(record.get("branch"))
    where: str = f" for {record['branch']} at {str(record.get('commit'))[:7]}" if shown else ""
    print(f"Recorded {args.action}{where}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
