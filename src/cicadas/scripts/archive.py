# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import argparse
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import tracing
from cleanup_worktree import cleanup_branches
from utils import (
    WorktreeDirtyError,
    active_dir_name_for_branch,
    emit,
    get_project_root,
    get_registry_dir,
    load_config,
    load_json,
    print_hint,
    remove_worktree,
    save_json,
)
from worktrees import list_worktrees


def _report_leftovers(root: Path, name: str, listed: list[str | None]) -> None:
    """List the initiative's worktrees that are still there, with the command that removes them."""
    known = {Path(p).resolve() for p in listed if p}
    left = [
        wt for wt in list_worktrees(root)[1:]
        if wt.get("branch") and Path(wt["path"]).exists()
        and (wt.get("owner", {}).get("initiative") == name or Path(wt["path"]).resolve() in known)
    ]
    if not left:
        return
    where = ", ".join(f"{wt['path']} ({wt['branch']})" for wt in left)
    command = " ".join(wt["branch"] for wt in sorted(left, key=lambda w: w["branch"].startswith("initiative/")))
    print(f"[INFO] Worktrees left for {name}: {where}. After the merge: cicadas.py cleanup-worktree {command} --yes")


def archive(name, type_="branch", force=False, delete_branches=False):
    root = get_project_root()
    cicadas = root / ".cicadas"
    registry = load_json(get_registry_dir() / "registry.json")

    registry_key = "initiatives" if type_ == "initiative" else "branches"

    if name not in registry.get(registry_key, {}):
        print(f"[ERR]  {type_.capitalize()} {name} not found in registry.")
        return

    initiative_name = name if type_ == "initiative" else registry.get("branches", {}).get(name, {}).get("initiative")
    tracer = tracing.init_tracer(load_config())
    parent_ctx = tracing.parent_context_for_initiative(initiative_name) if initiative_name else None
    span_name = "cicadas.initiative.archive" if type_ == "initiative" else "cicadas.branch.archive"

    with tracer.start_as_current_span(span_name, context=parent_ctx) as span:
        span.set_attribute("cicadas.name", name)
        span.set_attribute("cicadas.type", type_)

        # Worktree teardown
        if type_ == "initiative":
            wt = registry[registry_key][name].get("worktree_path")
            if wt:
                try:
                    remove_worktree(root, Path(wt), force=force)
                    print(f"[OK]   Worktree removed: {wt}")
                    registry[registry_key][name].pop("worktree_path", None)
                except WorktreeDirtyError:
                    print(f"[WARN] Worktree has uncommitted changes: {wt}")
                    print("[WARN] Use --force to remove anyway, or commit/stash changes first.")
                    sys.exit(1)

        if type_ == "branch":
            wt = registry[registry_key][name].get("worktree_path")
            if wt:
                try:
                    remove_worktree(root, Path(wt), force=force)
                    print(f"[OK]   Worktree removed: {wt}")
                    # Clear worktree_path from registry entry
                    registry[registry_key][name].pop("worktree_path", None)
                except WorktreeDirtyError:
                    print(f"[WARN] Worktree has uncommitted changes: {wt}")
                    print("[WARN] Use --force to remove anyway, or commit/stash changes first.")
                    sys.exit(1)

        # Move active specs to archive
        registry_entry = registry.get(registry_key, {}).get(name, {})
        active_name = name
        if type_ == "branch":
            active_name = active_dir_name_for_branch(name, registry_entry.get("initiative"))
        active = cicadas / "active" / active_name
        legacy_active = cicadas / "active" / name
        if type_ == "branch" and not active.exists() and legacy_active.exists():
            active = legacy_active
        ts = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        husk = cicadas / "archive" / f"{ts}-{active_name}"

        if active.exists():
            # Save metadata snapshot for unarchive
            metadata = {
                "name": name,
                "type": type_,
                "registry_entry": registry[registry_key][name],
                "timestamp": ts,
            }
            # If initiative, also snapshot associated branches that are about to be deregistered
            if type_ == "initiative":
                orphaned_branches = {
                    b: info for b, info in registry.get("branches", {}).items() 
                    if info.get("initiative") == name
                }
                if orphaned_branches:
                    metadata["associated_branches"] = orphaned_branches

            save_json(active / ".cicadas_metadata.json", metadata)

            if name.startswith("fix/") or name.startswith("tweak/") or name.startswith("skill/"):
                print("!!! LIGHTWEIGHT PATH SIGNIFICANCE CHECK !!!")
                print(f"Agent: Before archiving {name}, have you verified if this change warrants a Canon update?")
                print("If yes, perform a 'Reflect' operation to update .cicadas/canon/ before proceeding.")
                print("-" * 40)

            emit(name, "specs.archived", {"archive_name": husk.name, "type": type_})
            shutil.move(str(active), str(husk))
            print(f"[OK]   Archived active specs to {husk.name}")

        # Paths the registry listed, for worktrees made before owner records
        orphan_paths = [i["worktree_path"] for i in registry.get("branches", {}).values() if i.get("initiative") == name and i.get("worktree_path")]
        initiative_entry_path = registry_entry.get("worktree_path") if type_ == "initiative" else None

        # Remove from registry
        del registry[registry_key][name]

        # When archiving an initiative, also deregister any associated branches (and their worktrees)
        if type_ == "initiative":
            orphaned = [b for b, info in registry.get("branches", {}).items() if info.get("initiative") == name]
            for b in orphaned:
                wt = registry["branches"][b].get("worktree_path")
                if wt and force:
                    try:
                        remove_worktree(root, Path(wt), force=force)
                        print(f"[OK]   Worktree removed: {wt}")
                    except (WorktreeDirtyError, Exception) as e:
                        print(f"[WARN] Could not remove worktree for {b}: {e}")
                elif wt:
                    # Safe path: only removes if merged, pushed and clean (never --force, never branch -D)
                    cleanup_branches([b], yes=True, keep_branch=not delete_branches)
                del registry["branches"][b]
                print(f"[OK]   Deregistered associated branch: {b}")
            if orphaned and not delete_branches:
                print(f"[INFO] Delete merged local feature branches (and any leftover worktrees) with: "
                      f"cicadas.py cleanup-worktree {' '.join(orphaned)} --yes")

        save_json(get_registry_dir() / "registry.json", registry)
        print(f"[OK]   Deregistered {type_}: {name}")
        if type_ == "initiative":
            _report_leftovers(root, name, [initiative_entry_path, *orphan_paths])

    tracing.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Archive active specs and deregister from registry")
    parser.add_argument("name")
    parser.add_argument("--type", default="branch", choices=["branch", "initiative"], help="Type to archive: branch or initiative")
    parser.add_argument("--force", action="store_true", help="Force worktree removal even if dirty")
    parser.add_argument("--delete-branches", action="store_true", help="With --type initiative: also 'git branch -d' merged feature branches")
    parser.add_argument("--no-hints", action="store_true", help="Suppress next-step hints")
    args = parser.parse_args()
    archive(args.name, args.type, force=args.force, delete_branches=args.delete_branches)
    try:
        config = load_config()
    except Exception:
        config = {}
    print_hint([
        "You're done! Start your next initiative any time.",
        '  Tell your agent: 💬 "Start an initiative called <name>"',
    ], args, config)
