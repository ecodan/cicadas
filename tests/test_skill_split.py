# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Equivalence checks for the SKILL.md split.

The frozen baseline is origin/master's src/cicadas/SKILL.md. The line ledger must
hold one entry per non-blank baseline line, and each entry must say where that line
now lives. Kept lines must appear in their destination in the baseline order, with
the same number of copies. Every edit, merge and removal must carry an approval id
whose value the ledger records. These checks are deterministic and use only the stdlib.
"""

import hashlib
import json
import re
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

REPO: Path = Path(__file__).resolve().parent.parent
SHIPPED: Path = REPO / "src" / "cicadas"
BASELINE: Path = REPO / "tests" / "fixtures" / "skill-split-origin-SKILL.md"
LEDGER: Path = REPO / "tests" / "fixtures" / "skill-split-ledger.json"
BASELINE_SHA256: str = "f92dc9afd865d83cf1ff8d45d635ee0552f66d75fb19b7bfd0c2917d3c6ad722"
POINTER: re.Pattern[str] = re.compile(r"\{cicadas-dir\}/([A-Za-z0-9_./-]+)")
DISPOSITIONS: tuple[str, ...] = ("keep", "merge", "change", "remove")

sys.path.insert(0, str(REPO / "src" / "cicadas" / "scripts"))
import validate_skill  # noqa: E402


def nonblank_lines(text: str) -> list[tuple[int, str]]:
    return [(n, line) for n, line in enumerate(text.splitlines(), start=1) if line.strip()]


def check_coverage(doc: dict, baseline_text: str) -> list[str]:
    """Every non-blank baseline line has exactly one ledger entry with the same text."""
    errors: list[str] = []
    expected: dict[int, str] = dict(nonblank_lines(baseline_text))
    entries: list[dict] = doc.get("entries", [])
    counts: Counter[int] = Counter(e.get("line") for e in entries)
    for line, count in counts.items():
        if count > 1:
            errors.append(f"line {line} has {count} ledger entries")
    for line in sorted(set(expected) - set(counts)):
        errors.append(f"baseline line {line} has no ledger entry: {expected[line]!r}")
    for line in sorted(set(counts) - set(expected)):
        errors.append(f"ledger entry for line {line}, which is blank or past the end of the baseline")
    for e in entries:
        line = e.get("line")
        if line in expected and expected[line] != e.get("text"):
            errors.append(f"ledger text for line {line} does not match the baseline")
    return errors


def inside(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
    except ValueError:
        return False
    return True


def safe_dest(root: Path, dest: str) -> Path | None:
    """A destination is a relative file inside root/src/cicadas. Anything else is refused."""
    if not dest or Path(dest).is_absolute() or ".." in Path(dest).parts:
        return None
    path: Path = (root / dest).resolve()
    if not inside(path, (root / "src" / "cicadas").resolve()):
        return None
    return path if path.is_file() else None


def in_order(kept: list[str], lines: list[str]) -> bool:
    """True when every kept line appears in lines, in this order (subsequence)."""
    remaining = iter(lines)
    return all(any(line == wanted for line in remaining) for wanted in kept)


def approval_recorded(approvals: dict, approval_id: str) -> bool:
    value: object = approvals.get(approval_id)
    return isinstance(value, str) and bool(value.strip())


def check_copies(kept: list[str], lines: list[str]) -> list[str]:
    """Each kept text appears exactly as often as the ledger says, in baseline order."""
    errors: list[str] = []
    nonblank: list[str] = [line for line in lines if line.strip()]
    wanted: Counter[str] = Counter(kept)
    have: Counter[str] = Counter(line for line in nonblank if line in wanted)
    for text, count in wanted.items():
        if have[text] < count:
            errors.append(f"kept line missing a copy: {text!r} ({have[text]} of {count})")
        elif have[text] > count:
            errors.append(f"kept line repeated: {text!r} ({have[text]} copies, expected {count})")
    if not in_order(kept, nonblank):
        errors.append("kept lines are out of baseline order")
    return errors


def check_dispositions(doc: dict, root: Path) -> list[str]:
    """Each entry says where its line now lives; every edit needs a recorded approval."""
    errors: list[str] = []
    approvals: dict = doc.get("approvals", {})
    by_line: dict[int, dict] = {e.get("line"): e for e in doc.get("entries", [])}
    kept_by_dest: dict[str, list[str]] = {}
    merged_by_dest: dict[str, list[tuple[int, str]]] = {}
    for e in sorted(doc.get("entries", []), key=lambda x: x.get("line", 0)):
        line: int = e.get("line")
        disposition: str = e.get("disposition")
        text: str = e.get("text", "")
        if disposition not in DISPOSITIONS:
            errors.append(f"line {line}: unknown disposition {disposition!r}")
            continue
        if disposition == "keep":
            kept_by_dest.setdefault(e.get("dest", ""), []).append(text)
            continue
        approval_id: str | None = e.get("change_id") or e.get("merge_id") or e.get("removal_id")
        if not e.get("approved") or not approval_id or not approval_recorded(approvals, approval_id):
            errors.append(f"line {line}: {disposition} has no approval listed in the ledger")
        if disposition == "merge":
            target: dict | None = by_line.get(e.get("into"))
            if target is None or target.get("disposition") != "keep":
                errors.append(f"line {line}: merged into a line that is not kept")
            else:
                merged_by_dest.setdefault(target.get("dest", ""), []).append((line, text))
        elif disposition == "change":
            path: Path | None = safe_dest(root, e.get("dest", ""))
            if path is None or e.get("to", "") not in path.read_text(encoding="utf-8").splitlines():
                errors.append(f"line {line}: replacement text not found in {e.get('dest')}")
        # remove: the line is gone on purpose; its approval is checked above.
    for dest, kept in kept_by_dest.items():
        path = safe_dest(root, dest)
        if path is None:
            errors.append(f"destination {dest!r} is missing or escapes src/cicadas")
            continue
        errors.extend(check_copies(kept, path.read_text(encoding="utf-8").splitlines()))
    for dest, merged in merged_by_dest.items():
        path = safe_dest(root, dest)
        if path is None:
            errors.append(f"destination {dest!r} is missing or escapes src/cicadas")
            continue
        present: set[str] = set(path.read_text(encoding="utf-8").splitlines())
        for line, text in merged:
            if text not in present:
                errors.append(f"line {line}: merged text not found in {dest}")
    return errors


def check_pointers(root: Path) -> list[str]:
    """Every {cicadas-dir}/path written in shipped Markdown resolves to a file inside root."""
    errors: list[str] = []
    base: Path = root.resolve()
    for md in sorted(root.rglob("*.md")):
        if "__pycache__" in md.parts:
            continue
        for match in POINTER.finditer(md.read_text(encoding="utf-8")):
            target: str = match.group(1).rstrip("./")
            resolved: Path = (root / target).resolve() if target else base
            if not target or not inside(resolved, base) or not resolved.exists():
                errors.append(f"{md.relative_to(root)}: pointer {{cicadas-dir}}/{match.group(1)} does not resolve")
    return errors


def check_gates(root: Path) -> list[str]:
    return list(validate_skill.validate_headless(root))


class TestSkillSplitEquivalence(unittest.TestCase):
    def setUp(self) -> None:
        self.baseline_text: str = BASELINE.read_text(encoding="utf-8")
        self.doc: dict = json.loads(LEDGER.read_text(encoding="utf-8"))

    def test_baseline_is_the_pinned_origin_master_file(self) -> None:
        self.assertEqual(hashlib.sha256(BASELINE.read_bytes()).hexdigest(), BASELINE_SHA256)

    def test_ledger_covers_every_non_blank_baseline_line(self) -> None:
        self.assertEqual(check_coverage(self.doc, self.baseline_text), [])

    def test_every_kept_line_is_verbatim_and_in_order_in_its_destination(self) -> None:
        self.assertEqual(check_dispositions(self.doc, REPO), [])

    def test_pointers_in_shipped_instructions_resolve(self) -> None:
        self.assertEqual(check_pointers(SHIPPED), [])

    def test_gate_markers_map_to_headless(self) -> None:
        self.assertEqual(check_gates(SHIPPED), [])

    def test_checker_catches_a_missing_ledger_line(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        doc["entries"] = doc["entries"][1:]
        self.assertTrue(any("has no ledger entry" in e for e in check_coverage(doc, self.baseline_text)))

    def test_checker_catches_a_duplicate_ledger_line(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        doc["entries"].append(doc["entries"][0])
        self.assertTrue(any("ledger entries" in e for e in check_coverage(doc, self.baseline_text)))

    def _root_with_core(self, text: str) -> Path:
        root: Path = Path(tempfile.mkdtemp())
        (root / "src" / "cicadas").mkdir(parents=True)
        (root / "src" / "cicadas" / "SKILL.md").write_text(text, encoding="utf-8")
        return root

    def test_checker_catches_a_silent_edit_to_a_kept_line(self) -> None:
        text: str = (SHIPPED / "SKILL.md").read_text(encoding="utf-8").replace("Never start writing code", "Start writing code", 1)
        errors: list[str] = check_dispositions(self.doc, self._root_with_core(text))
        self.assertTrue(any("kept line missing a copy" in e for e in errors), errors)

    def test_checker_catches_a_dropped_copy_of_a_repeated_line(self) -> None:
        lines: list[str] = (SHIPPED / "SKILL.md").read_text(encoding="utf-8").splitlines()
        first: int = next(i for i, line in enumerate(lines) if line == "---")
        del lines[first]
        errors: list[str] = check_dispositions(self.doc, self._root_with_core("\n".join(lines) + "\n"))
        self.assertTrue(any("'---' (6 of 7)" in e for e in errors), errors)

    def test_checker_catches_an_extra_copy_of_a_kept_line(self) -> None:
        lines: list[str] = (SHIPPED / "SKILL.md").read_text(encoding="utf-8").splitlines()
        title: int = next(i for i, line in enumerate(lines) if line == "# Cicadas: Orchestrator")
        lines.insert(title, "# Cicadas: Orchestrator")
        errors: list[str] = check_dispositions(self.doc, self._root_with_core("\n".join(lines) + "\n"))
        self.assertTrue(any("repeated" in e and "Orchestrator" in e for e in errors), errors)

    def test_checker_catches_two_kept_lines_swapped(self) -> None:
        lines: list[str] = (SHIPPED / "SKILL.md").read_text(encoding="utf-8").splitlines()
        a: int = next(i for i, line in enumerate(lines) if line.startswith("1. **No Unplanned Work**"))
        b: int = next(i for i, line in enumerate(lines) if line.startswith("2. **Branch Only**"))
        lines[a], lines[b] = lines[b], lines[a]
        errors: list[str] = check_dispositions(self.doc, self._root_with_core("\n".join(lines) + "\n"))
        self.assertTrue(any("out of baseline order" in e for e in errors), errors)

    def test_checker_rejects_an_unapproved_merge(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        target: dict = doc["entries"][0]
        doc["entries"][1] = {"line": doc["entries"][1]["line"], "text": doc["entries"][1]["text"], "disposition": "merge", "into": target["line"]}
        self.assertTrue(any("no approval" in e for e in check_dispositions(doc, REPO)))

    def test_checker_accepts_an_approved_merge_into_a_kept_line(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        doc["approvals"] = {"M1": "owner approved 2026-12-29"}
        target: dict = doc["entries"][0]
        merged: dict = doc["entries"][1]
        doc["entries"][1] = {
            "line": merged["line"],
            "text": merged["text"],
            "disposition": "merge",
            "into": target["line"],
            "merge_id": "M1",
            "approved": True,
        }
        self.assertEqual(check_dispositions(doc, REPO), [])

    def test_checker_rejects_an_empty_approval_value(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        doc["approvals"] = {"X1": ""}
        target: dict = doc["entries"][0]
        doc["entries"][1] = {
            "line": doc["entries"][1]["line"],
            "text": doc["entries"][1]["text"],
            "disposition": "remove",
            "removal_id": "X1",
            "approved": True,
            "into": target["line"],
        }
        self.assertTrue(any("no approval" in e for e in check_dispositions(doc, REPO)))

    def test_checker_rejects_a_kept_line_pointing_at_the_baseline_fixture(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        doc["entries"][0]["dest"] = "tests/fixtures/skill-split-origin-SKILL.md"
        self.assertTrue(any("missing or escapes src/cicadas" in e for e in check_dispositions(doc, REPO)))

    def test_checker_rejects_a_destination_outside_the_repository(self) -> None:
        doc: dict = json.loads(json.dumps(self.doc))
        doc["entries"][0]["dest"] = "../../../etc/hosts"
        self.assertTrue(any("escapes" in e for e in check_dispositions(doc, REPO)))

    def test_checker_catches_an_unresolved_pointer(self) -> None:
        root: Path = Path(tempfile.mkdtemp())
        (root / "SKILL.md").write_text("Read {cicadas-dir}/operations/missing.md first.\n", encoding="utf-8")
        self.assertTrue(any("does not resolve" in e for e in check_pointers(root)))

    def test_checker_rejects_a_pointer_that_escapes_the_root(self) -> None:
        root: Path = Path(tempfile.mkdtemp())
        (root / "SKILL.md").write_text("Read {cicadas-dir}/../../../../etc/hosts now.\n", encoding="utf-8")
        self.assertTrue(any("does not resolve" in e for e in check_pointers(root)))


if __name__ == "__main__":
    unittest.main()
