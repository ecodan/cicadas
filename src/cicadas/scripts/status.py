# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cleanup_worktree import WorktreeInfo, stale_days_setting, worktree_report
from utils import default_ref, get_default_branch, get_project_root, get_registry_dir, hints_enabled, load_config, load_json, print_hint
from worktrees import has_landed


def _print_worktrees(root: Path, registry: dict) -> None:
    """Every linked worktree, then the stale ones. Registry paths that are gone are listed as missing."""
    try:
        days, _ = stale_days_setting(load_config())
        report: list[WorktreeInfo] = worktree_report(root, registry, get_default_branch(root), default_ref(root), days)
    except Exception as e:
        print(f"\n[WARN] Could not read worktrees: {e}")
        report = []

    entries = [(f"initiative/{n}", i) for n, i in registry.get("initiatives", {}).items()] + list(registry.get("branches", {}).items())
    recorded: list[tuple[str, str]] = [(n, i["worktree_path"]) for n, i in entries if i.get("worktree_path")]
    listed: set[Path] = {Path(w.path).resolve() for w in report} | {root.resolve()}
    gone: list[WorktreeInfo] = [WorktreeInfo(path=p, branch=n, missing=not Path(p).exists()) for n, p in recorded if Path(p).resolve() not in listed]

    if report or gone:
        print(f"\nWorktrees ({len(report) + len(gone)}):")
        for info in report + gone:
            print(f"  {info.row()}")
    stale = [w for w in report if w.reasons]
    if stale:
        print(f"\nStale worktrees ({len(stale)}):")
        for info in stale:
            print(f"  {info.stale_line()}")
        print("  Clean up: cicadas.py cleanup-worktree <branch> --yes   (orphans: git worktree prune)")


def _headless_line(cicadas_dir: Path, initiative: str) -> str | None:
    """`Headless: {phase} ({outcome})` for an initiative that has a run.json, else None."""
    for sub in ("active", "drafts"):
        path: Path = cicadas_dir / sub / initiative / "run.json"
        if path.exists():
            try:
                data: dict = json.loads(path.read_text())
                line: str = f"Headless: {data.get('phase', '?')} ({data.get('outcome') or 'in progress'})"
                n_warn: int = len((data.get("decision") or {}).get("warnings") or [])
                return line + (f", {n_warn} warning{'s' if n_warn != 1 else ''}" if n_warn else "")
            except (OSError, ValueError):
                return "Headless: unreadable run.json"
    return None


def _recent_events(initiative: str, n: int = 5) -> list[dict]:
    """Return up to n most recent events for an initiative; empty list if unavailable."""
    try:
        from get_events import get_events  # lazy import — get_events.py may not always be in sys.path
        return get_events(initiative, last=n)
    except Exception:
        return []


def _is_merged_into(root: Path, source_ref: str, target_ref: str) -> bool:
    """True once source's own work is in target: the same rule as the Worktrees section."""
    return has_landed(root, source_ref, target_ref)


def _ref_exists(root: Path, ref: str) -> bool:
    """Return True if ref or branch name exists."""
    try:
        subprocess.run(["git", "rev-parse", "--verify", ref], cwd=root, check=True, capture_output=True)
        return True
    except subprocess.CalledProcessError:
        return False


def _lifecycle_merge_status(
    root: Path,
    cicadas: Path,
    registry: dict,
    initiative_name: str,
    merge_ref: str | None,
) -> tuple[list[tuple[str, str]], str | None]:
    """For one initiative with active lifecycle, return (merged_pairs, next_step_name)."""
    active_dir: Path = cicadas / "active" / initiative_name
    lifecycle_path: Path = active_dir / "lifecycle.json"
    if not lifecycle_path.exists():
        return [], None
    lifecycle: dict = load_json(lifecycle_path)
    steps: list[dict] = lifecycle.get("steps", [])
    if not steps:
        return [], None

    initiative_branch: str = f"initiative/{initiative_name}"
    branches: dict = registry.get("branches", {})
    feat_branches: list[str] = [
        n for n, i in branches.items()
        if i.get("initiative") == initiative_name and not (n.startswith("fix/") or n.startswith("tweak/"))
    ]

    merged: list[tuple[str, str]] = [(fb, initiative_branch) for fb in feat_branches if _is_merged_into(root, fb, initiative_branch)]
    initiative_landed: bool = merge_ref is not None and _is_merged_into(root, initiative_branch, merge_ref)
    if initiative_landed:
        merged.append((initiative_branch, merge_ref))

    # Next step: if initiative merged to default -> done; elif all features merged -> complete initiative; else complete feature
    next_step: str | None = None
    if initiative_landed:
        next_step = "Initiative complete (merge to default done)."
    elif feat_branches and all(_is_merged_into(root, fb, initiative_branch) for fb in feat_branches):
        next_step = next((s.get("name") for s in steps if s.get("id") == "complete_initiative"), steps[-1].get("name") if steps else None)
    else:
        next_step = next((s.get("name") for s in steps if s.get("id") == "complete_feature"), "Complete each feature")

    return merged, next_step


def _infer_next_step(registry: dict, cicadas_exists: bool) -> list[str] | None:
    """Infer next step hint lines based on registry state.

    Returns a list of hint lines if a next-step hint should be shown,
    or None if lifecycle.json is present (lifecycle-based hints already handle this).

    Scenarios:
      1. No .cicadas/ exists → init hint
      2. .cicadas/ exists but no initiatives → start initiative hint
      3. Initiatives exist but no feature branches → build partition hint
      4. Feature branches exist but no lifecycle.json → complete partition hint
      5. Lifecycle.json present → return None (lifecycle-based hints take over)
    """
    if not cicadas_exists:
        return [
            "No Cicadas project found.",
            '  Tell your agent: 💬 "Initialize cicadas"',
        ]

    initiatives = registry.get("initiatives", {})
    if not initiatives:
        return [
            "Start your first initiative.",
            '  Tell your agent: 💬 "Start an initiative called <name>"',
        ]

    branches = registry.get("branches", {})
    feature_branches = [
        n for n, i in branches.items()
        if i.get("initiative") in initiatives and not (n.startswith("fix/") or n.startswith("tweak/") or n.startswith("skill/"))
    ]

    if not feature_branches:
        return [
            "Next: build your first partition.",
            '  Tell your agent: 💬 "Implement partition <name>"',
        ]

    # Check if any initiative has a lifecycle.json
    root = get_project_root()
    cicadas_dir = root / ".cicadas"
    for init_name in initiatives:
        lifecycle_path = cicadas_dir / "active" / init_name / "lifecycle.json"
        if lifecycle_path.exists():
            # Lifecycle-based hints will handle this case
            return None

    # Feature branches exist but no lifecycle.json found
    return [
        "Next: complete the current partition.",
        '  Tell your agent: 💬 "Code review and complete partition"',
    ]


def show_status(args: argparse.Namespace | None = None) -> None:
    root: Path = get_project_root()
    cicadas: Path = root / ".cicadas"
    cicadas_exists: bool = cicadas.exists()

    # Handle missing .cicadas/ gracefully
    if not cicadas_exists:
        print("Project: " + root.name + "\n")
        print("No Cicadas project initialized in this directory.")
        try:
            config = load_config()
        except Exception:
            config = {}
        hint_lines = _infer_next_step({}, cicadas_exists=False)
        if hint_lines:
            print()
            print_hint(hint_lines, args, config)
        return

    try:
        registry: dict = load_json(get_registry_dir() / "registry.json")
    except Exception:
        registry = {}

    print(f"Project: {root.name}\n")

    initiatives: dict = registry.get("initiatives", {})
    print(f"Active Initiatives ({len(initiatives)}):")
    for name, info in initiatives.items():
        signals: list = info.get("signals", [])
        print(f"  - {name}: {info['intent']}")
        if signals:
            print(f"    Signals ({len(signals)}):")
            for s in signals[-3:]:  # Show last 3
                print(f"      [{s['timestamp']}] ({s.get('from_branch', '?')}): {s['message']}")
        hl: str | None = _headless_line(get_registry_dir(), name)
        if hl:
            print(f"    {hl}")
        recent: list[dict] = _recent_events(name)
        if recent:
            print(f"    Recent events ({len(recent)}):")
            for ev in recent:
                ts: str = ev.get("timestamp", "")[:19].replace("T", " ")
                print(f"      [{ts}] {ev.get('type', '?')} (branch: {ev.get('branch', '?')})")

    branches: dict = registry.get("branches", {})
    features: dict = {n: i for n, i in branches.items() if not (n.startswith("fix/") or n.startswith("tweak/") or n.startswith("skill/"))}
    fixes: dict = {n: i for n, i in branches.items() if n.startswith("fix/")}
    tweaks: dict = {n: i for n, i in branches.items() if n.startswith("tweak/")}
    skills: dict = {n: i for n, i in branches.items() if n.startswith("skill/")}

    if features:
        print(f"\nActive Feature Branches ({len(features)}):")
        for name, info in features.items():
            initiative = info.get("initiative", "standalone")
            print(f"  - {name}: {info['intent']} (Initiative: {initiative}, Modules: {', '.join(info.get('modules', []))})")

    if fixes:
        print(f"\nActive Bugs ({len(fixes)}):")
        for name, info in fixes.items():
            print(f"  - {name}: {info['intent']} (Modules: {', '.join(info.get('modules', []))})")

    if tweaks:
        print(f"\nActive Tweaks ({len(tweaks)}):")
        for name, info in tweaks.items():
            print(f"  - {name}: {info['intent']} (Modules: {', '.join(info.get('modules', []))})")

    if skills:
        print(f"\nActive Skills ({len(skills)}):")
        for name, info in skills.items():
            print(f"  - {name}: {info['intent']}")

    _print_worktrees(root, registry)

    # Lifecycle and merge status (git-based, local refs only; run 'git fetch' first for remote state)
    try:
        merge_ref: str | None = default_ref(root)
        for init_name in initiatives:
            merged_pairs, next_step = _lifecycle_merge_status(root, cicadas, registry, init_name, merge_ref)
            if merged_pairs or next_step:
                print(f"\nLifecycle ({init_name}):")
                for src, tgt in merged_pairs:
                    print(f"  Merged: {src} → {tgt}")
                if next_step:
                    print(f"  Next: {next_step}")
                print("  (Tip: run 'git fetch' first for up-to-date remote merge state)")
    except (KeyError, TypeError, ValueError):
        pass

    # Print inferred next-step hint if no lifecycle.json exists
    try:
        config = load_config()
    except Exception:
        config = {}
    hint_lines = _infer_next_step(registry, cicadas_exists=True)
    if hint_lines:
        print()
        print_hint(hint_lines, args, config)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Show Cicadas project status")
    parser.add_argument("--no-hints", action="store_true", help="Suppress next-step hints")
    args = parser.parse_args()
    show_status(args)
