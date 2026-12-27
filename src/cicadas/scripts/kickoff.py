# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import argparse
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import tracing
from amendments import save_originals
from utils import create_worktree, emit, ensure_ignore_rules, get_project_root, get_registry_dir, load_config, load_json, parse_partitions_dag, print_hint, review_setting, save_json, worktree_path, worktree_policy


def _approval_gate(name: str) -> None:
    """Fail closed: a headless (or gated) initiative cannot be kicked off without a valid approval."""
    from run_state import approval_required, approval_valid

    if not approval_required(name):
        return
    check = approval_valid(name)
    if not check.ok:
        print(f"[ERR]  {check.code}: {check.message}")
        print(f"fix: cicadas headless decide|approve {name} (or unset CICADAS_REQUIRE_APPROVAL)")
        sys.exit(1)


def _create_initiative_branch(root: Path, registry: dict[str, Any], name: str, should_create_worktree: bool) -> None:
    # Create initiative branch without switching (stay on current branch)
    branch_name = f"initiative/{name}"
    try:
        subprocess.run(["git", "branch", branch_name], check=True, cwd=root)
        print(f"[OK]   Created initiative branch: {branch_name}")
    except subprocess.CalledProcessError:
        print(f"[WARN] Could not create git branch {branch_name}")

    try:
        subprocess.run(["git", "push", "-u", "origin", branch_name], check=True, cwd=root)
        print(f"[INFO] Pushed {branch_name} to remote.")
    except subprocess.CalledProcessError:
        print(f"[WARN] Could not push {branch_name} to remote. Push manually: git push -u origin {branch_name}")

    if should_create_worktree:
        wt_dir = worktree_path(root, branch_name)
        try:
            created = create_worktree(root, branch_name, wt_dir, initiative=name)
            registry["initiatives"][name]["worktree_path"] = str(created)
            save_json(get_registry_dir() / "registry.json", registry)
            print(f"[OK]   Worktree created: {created}")
            print(f"[INFO] Open this initiative in: {created}")
        except Exception as e:
            print(f"[WARN] Could not create worktree: {e}")
    else:
        print("[INFO] Initiative worktree creation is disabled by default; continuing in the current workspace.")


def kickoff(name: str, intent: str, owner: str = "unknown", force_worktree: bool = False, branch_ready: bool = False) -> bool:
    """Promote drafts, register and create the initiative branch. `branch_ready` means the caller is already on it.

    Returns False when the originals could not be saved, so nothing was kicked off.
    """
    _approval_gate(name)
    root = get_project_root()
    cicadas = root / ".cicadas"
    registry = load_json(get_registry_dir() / "registry.json")
    policy = worktree_policy(load_config())
    tracer = tracing.init_tracer(load_config())

    if name in registry.get("initiatives", {}):
        print(f"[ERR]  Initiative {name} already exists.")
        return True

    with tracer.start_as_current_span("cicadas.initiative.kickoff") as span:
        span.set_attribute("cicadas.initiative", name)
        span.set_attribute("cicadas.intent", intent)
        span.set_attribute("cicadas.owner", owner)

        active_dir = cicadas / "active" / name
        active_dir.mkdir(parents=True, exist_ok=True)

        # Promote drafts
        drafts_dir = cicadas / "drafts" / name
        if drafts_dir.exists():
            print(f"[INFO] Promoting drafts for initiative: {name}...")
            try:
                saved: list[str] = save_originals(drafts_dir)  # before anything moves, so a failure changes nothing
            except OSError as error:
                print(f"[ERR]  Could not save the original specs, so {name} was not kicked off: {error}")
                return False
            if saved:
                print(f"[INFO] Saved the approved wording of {', '.join(saved)} in original/. Commit it with the specs; later changes use `cicadas amend`.")
            for item in drafts_dir.iterdir():
                if item.name.startswith("."):
                    continue
                shutil.move(str(item), str(active_dir / item.name))
            try:
                drafts_dir.rmdir()
            except OSError:
                pass
        else:
            print(f"[WARN] No drafts found for {name}. Creating empty initiative.")

        # Register
        registry.setdefault("initiatives", {})[name] = {"intent": intent, "owner": owner, "signals": [], "created_at": datetime.now(UTC).isoformat()}
        save_json(get_registry_dir() / "registry.json", registry)
        ensure_ignore_rules(root)
        emit(name, "initiative.kicked_off", {"intent": intent})
        try:
            from run_state import mark_kicked_off

            mark_kicked_off(name)
        except Exception as e:  # never let run bookkeeping break kickoff itself
            print(f"[WARN] could not mark headless run kicked_off: {e}")

        ctx = tracing.span_context_hex(span)
        if ctx:
            tracing.store_trace_context(name, *ctx)

        # Detect parallel partitions and run pre-execution conflict check
        approach_path = active_dir / "approach.md"
        partitions = parse_partitions_dag(approach_path)
        parallel = [p["name"] for p in partitions if p.get("depends_on") == []]
        if parallel:
            print(f"[INFO] Parallel partitions detected: {', '.join(parallel)}")
            print(f"[INFO] Running conflict check before parallel execution...")
            from check import check_conflicts
            has_conflicts = check_conflicts(initiative_name=name)
            if has_conflicts:
                print(f"[WARN] Resolve module conflicts in approach.md before starting parallel branches.")
            else:
                print(f"[OK]   No module conflicts detected.")

        if not branch_ready:
            _create_initiative_branch(root, registry, name, force_worktree or policy["initiatives"])

        print(f"[OK]   Initiative kicked off: {name}")
        model, source = review_setting("review_model")
        if model:
            print(f"[INFO] Review model: {model} ({source} setting)")
        else:
            print("[WARN] No review model is set. Set one with `cicadas init --review-model <model or auto>`.")

    tracing.flush()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kickoff an initiative: promote drafts to active, register, create branch")
    parser.add_argument("name")
    parser.add_argument("--intent", required=True)
    parser.add_argument("--worktree", action="store_true", help="Create a linked worktree even if initiative worktrees are disabled by config")
    parser.add_argument("--no-hints", action="store_true", help="Suppress next-step hints")
    args = parser.parse_args()
    if not kickoff(args.name, args.intent, force_worktree=args.worktree):
        raise SystemExit(1)
    try:
        config = load_config()
    except Exception:
        config = {}
    print_hint([
        "Next: build your first partition",
        '  Tell your agent: 💬 "Implement partition <name>"',
    ], args, config)
