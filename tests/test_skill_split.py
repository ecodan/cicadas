# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Equivalence checks for the SKILL.md split.

The frozen baseline is origin/master's src/cicadas/SKILL.md. The line ledger
must hold one entry per non-blank baseline line, and each entry must say where
that line now lives. These checks are deterministic and use only the stdlib.
"""

import hashlib
import json
import re
import shutil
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
    counts: Counter = Counter(e.get("line") for e in entries)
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


def _holds(root: Path, dest: str, text: str) -> bool:
    path = root / dest
    if not path.is_file():
        return False
    return any(line == text for line in path.read_text(encoding="utf-8").splitlines())


def check_dispositions(doc: dict, root: Path) -> list[str]:
    """Each entry says where its line now lives; edits and removals need owner approval."""
    errors: list[str] = []
    by_line: dict[int, dict] = {e.get("line"): e for e in doc.get("entries", [])}
    for e in doc.get("entries", []):
        line, disposition, text = e.get("line"), e.get("disposition"), e.get("text", "")
        if disposition not in DISPOSITIONS:
            errors.append(f"line {line}: unknown disposition {disposition!r}")
        elif disposition == "keep":
            if not _holds(root, e.get("dest", ""), text):
                errors.append(f"line {line}: kept text not found verbatim in {e.get('dest')}")
        elif disposition == "merge":
            target = by_line.get(e.get("into"))
            if target is None or not _holds(root, target.get("dest", ""), target.get("text", "")):
                errors.append(f"line {line}: merged into a line that is not present in its destination")
        elif disposition == "change":
            if not e.get("approved"):
                errors.append(f"line {line}: change {e.get('change_id')} is not approved")
            elif not _holds(root, e.get("dest", ""), e.get("to", "")):
                errors.append(f"line {line}: replacement text not found in {e.get('dest')}")
        elif disposition == "remove":
            if not e.get("approved"):
                errors.append(f"line {line}: removal {e.get('removal_id')} is not approved")
    return errors


def check_pointers(root: Path) -> list[str]:
    """Every {cicadas-dir}/path written in shipped instructions resolves to a file."""
    errors: list[str] = []
    for md in sorted(root.rglob("*.md")):
        if "__pycache__" in md.parts:
            continue
        for match in POINTER.finditer(md.read_text(encoding="utf-8")):
            target = match.group(1).rstrip("./")
            if not target or not (root / target).exists():
                errors.append(f"{md.relative_to(root)}: pointer {{cicadas-dir}}/{match.group(1)} does not resolve")
    return errors


def check_gates(root: Path) -> list[str]:
    return list(validate_skill.validate_headless(root))


class TestSkillSplitEquivalence(unittest.TestCase):
    def setUp(self) -> None:
        self.baseline_text: str = BASELINE.read_text(encoding="utf-8")
        self.doc: dict = json.loads(LEDGER.read_text(encoding="utf-8"))

    def test_baseline_is_the_pinned_origin_master_file(self) -> None:
        digest = hashlib.sha256(BASELINE.read_bytes()).hexdigest()
        self.assertEqual(digest, BASELINE_SHA256)

    def test_ledger_covers_every_non_blank_baseline_line(self) -> None:
        self.assertEqual(check_coverage(self.doc, self.baseline_text), [])

    def test_every_kept_line_is_verbatim_in_its_destination(self) -> None:
        self.assertEqual(check_dispositions(self.doc, REPO), [])

    def test_pointers_in_shipped_instructions_resolve(self) -> None:
        self.assertEqual(check_pointers(SHIPPED), [])

    def test_gate_markers_map_to_headless(self) -> None:
        self.assertEqual(check_gates(SHIPPED), [])

    def test_checker_catches_a_missing_ledger_line(self) -> None:
        doc = json.loads(json.dumps(self.doc))
        doc["entries"] = doc["entries"][1:]
        self.assertTrue(any("has no ledger entry" in e for e in check_coverage(doc, self.baseline_text)))

    def test_checker_catches_a_duplicate_ledger_line(self) -> None:
        doc = json.loads(json.dumps(self.doc))
        doc["entries"].append(doc["entries"][0])
        self.assertTrue(any("ledger entries" in e for e in check_coverage(doc, self.baseline_text)))

    def test_checker_catches_a_silent_edit_to_a_kept_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src" / "cicadas").mkdir(parents=True)
            shipped = SHIPPED / "SKILL.md"
            edited = shipped.read_text(encoding="utf-8").replace("Never start writing code", "Start writing code", 1)
            (root / "src" / "cicadas" / "SKILL.md").write_text(edited, encoding="utf-8")
            errors = check_dispositions(self.doc, root)
        self.assertTrue(any("not found verbatim" in e for e in errors))

    def test_checker_catches_an_unresolved_pointer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SKILL.md").write_text("Read {cicadas-dir}/operations/missing.md first.\n", encoding="utf-8")
            self.assertTrue(check_pointers(root))


if __name__ == "__main__":
    unittest.main()
