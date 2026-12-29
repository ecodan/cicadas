# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Measure the size of the split skill: the core, and what each activity loads.

Tokens are estimated as characters / 4, the same rule the tech design used, so the
numbers can be compared with its projections. The baseline is the frozen origin/master
SKILL.md. Not shipped with Cicadas.

Usage: python3 tools/skill_split/measure.py [--json]
"""

import argparse
import json
from pathlib import Path

REPO: Path = Path(__file__).resolve().parents[2]
SKILL_DIR: Path = REPO / "src" / "cicadas"
BASELINE: Path = REPO / "tests" / "fixtures" / "skill-split-origin-SKILL.md"
CORE_CAP_CHARS: int = 12000

# Each activity loads the core plus the files listed for it.
PATHS: dict[str, list[str]] = {
    "every turn (core)": [],
    "start an initiative": ["operations/start.md"],
    "feature branch and PR": ["operations/feature.md"],
    "completing an initiative": ["operations/completion.md"],
    "bug fix or tweak": ["operations/tweak-fix.md"],
    "handoff and resume": ["operations/handoff.md"],
    "status and signals": ["operations/events.md"],
    "CLI reference": ["reference/cli.md"],
}


def tokens(chars: int) -> int:
    return round(chars / 4)


def measure() -> dict:
    core: int = len((SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))
    rows: list[dict] = []
    for label, files in PATHS.items():
        chars: int = core + sum(len((SKILL_DIR / f).read_text(encoding="utf-8")) for f in files)
        rows.append({"path": label, "files": ["SKILL.md", *files], "chars": chars, "tokens": tokens(chars)})
    everything: int = core + sum(
        len(p.read_text(encoding="utf-8")) for p in [*(SKILL_DIR / "operations").glob("*.md"), SKILL_DIR / "reference" / "cli.md"]
    )
    baseline: int = len(BASELINE.read_text(encoding="utf-8"))
    return {
        "core_chars": core,
        "core_cap_chars": CORE_CAP_CHARS,
        "core_within_cap": core <= CORE_CAP_CHARS,
        "core_tokens": tokens(core),
        "baseline_chars": baseline,
        "baseline_tokens": tokens(baseline),
        "all_files_chars": everything,
        "all_files_tokens": tokens(everything),
        "paths": rows,
    }


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args: argparse.Namespace = parser.parse_args()
    report: dict = measure()
    if args.json:
        print(json.dumps(report, indent=1))
        return
    print(f"baseline SKILL.md (origin/master): {report['baseline_chars']} chars, ~{report['baseline_tokens']} tokens")
    print(f"core SKILL.md: {report['core_chars']} chars (cap {report['core_cap_chars']}), ~{report['core_tokens']} tokens, "
          f"within cap: {report['core_within_cap']}")
    print(f"all procedure files together: ~{report['all_files_tokens']} tokens")
    print()
    print(f"{'activity':<26}{'tokens':>8}  files")
    for row in report["paths"]:
        print(f"{row['path']:<26}{row['tokens']:>8}  {', '.join(row['files'])}")


if __name__ == "__main__":
    main()
