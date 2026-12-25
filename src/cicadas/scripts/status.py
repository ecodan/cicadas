# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cleanup_worktree import find_stale
from utils import get_default_branch, get_project_root, get_registry_dir, load_json, hints_enabled, print_hint, load_config


def _worktree_rows(registry: dict) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for name, info in registry.get("initiatives", {}).items():
        wt = info.get("worktree_path")
        if wt:
            rows.append((f"initiative/{name}", wt))
    for name, info in registry.get("branches", {}).items():
        wt = info.get("worktree_path")
        if wt:
            rows.append((name, wt))
    return rows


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
    """Return True if source is merged into target (source's tip is ancestor of target's tip).

    A source whose tip is identical to the target's tip has trivially never diverged —
    `merge-base --is-ancestor` reports that as an ancestor, which would otherwise produce
    a false positive for branches that were just created and have done no work yet. Require
    the tips to differ so "merged" only fires once the source has actually diverged and that
    divergence has landed in the target.
    """
    try:
        source_sha = subprocess.run(
            ["git", "rev-parse", source_ref], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()
        target_sha = subprocess.run(
            ["git", "rev-parse", target_ref], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()
        if source_sha == target_sha:
            return False
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", source_ref, target_ref],
            cwd=root,
            check=True,
            capture_output=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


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
    default_branch: str,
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

    merged: list[tuple[str, str]] = []
    # Check each feature -> initiative (use refs/heads/ for local)
    for fb in feat_branches:
        if _ref_exists(root, fb) and _ref_exists(root, initiative_branch):
            if _is_merged_into(root, fb, initiative_branch):
                merged.append((fb, initiative_branch))
    # Check initiative -> default
    if _ref_exists(root, initiative_branch) and _ref_exists(root, default_branch):
        if _is_merged_into(root, initiative_branch, default_branch):
            merged.append((initiative_branch, default_branch))

    # Next step: if initiative merged to default -> done; elif all features merged -> complete initiative; else complete feature
    next_step: str | None = None
    if _ref_exists(root, initiative_branch) and _is_merged_into(root, initiative_branch, default_branch):
        next_step = "Initiative complete (merge to default done)."
    elif feat_branches and all(_ref_exists(root, fb) and _is_merged_into(root, fb, initiative_branch) for fb in feat_branches):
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

    # Worktrees section — only shown if any branches have worktree_path recorded
    worktree_rows = _worktree_rows(registry)
    if worktree_rows:
        print(f"\nWorktrees ({len(worktree_rows)}):")
        for name, wt in worktree_rows:
            from pathlib import Path as _Path
            wt_path = _Path(wt)
            if not wt_path.exists():
                print(f"  {name}  →  {wt}  [MISSING]")
            else:
                try:
                    status_out = subprocess.check_output(
                        ["git", "-C", wt, "status", "--porcelain"],
                        stderr=subprocess.DEVNULL,
                    ).decode().strip()
                    state = "[dirty]" if status_out else "[clean]"
                except subprocess.CalledProcessError:
                    state = "[unknown]"
                try:
                    head = subprocess.check_output(
                        ["git", "-C", wt, "log", "-1", "--oneline"],
                        stderr=subprocess.DEVNULL,
                    ).decode().strip()
                except subprocess.CalledProcessError:
                    head = ""
                print(f"  {name}  →  {wt}  {state}  {head}")

    # Stale worktrees: merged branch still has a worktree, or orphaned/prunable entries
    try:
        stale = find_stale(root, registry, get_default_branch())
    except Exception:
        stale = []
    if stale:
        print(f"\nStale worktrees ({len(stale)}):")
        for kind, path, detail in stale:
            print(f"  [{kind}] {path}  ({detail})")
        print("  Clean up: cicadas.py cleanup-worktree <branch> --yes   (orphans: git worktree prune)")

    # Lifecycle and merge status (git-based, local refs only; run 'git fetch' first for remote state)
    try:
        default_branch: str = get_default_branch()
        for init_name in initiatives:
            merged_pairs, next_step = _lifecycle_merge_status(root, cicadas, registry, init_name, default_branch)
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
