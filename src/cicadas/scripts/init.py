# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import argparse
import shutil
import stat
from pathlib import Path

from utils import ensure_ignore_rules, get_project_root, load_config, print_hint, save_json, save_user_settings

_HOOKS_SRC = Path(__file__).parent / "hooks"


def _is_first_run(root: Path) -> bool:
    """Return True if .cicadas/ was just created (does not already exist)."""
    return not (root / ".cicadas").exists()


def _offer_tutorial(root: Path) -> None:
    """Prompt the user to run the interactive tutorial; run it if they say yes."""
    import sys

    if not sys.stdin.isatty():
        return
    print()
    try:
        answer = input("  Would you like to run the Cicadas tutorial now? [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if answer in ("", "y", "yes"):
        # Deferred import: tutorial.py is a sibling script, not a package.
        # Importing at module level would require sys.path to already include
        # the scripts directory at init.py load time, which isn't guaranteed
        # when init.py is imported by other modules (e.g. tests). Deferring
        # keeps init.py importable without side-effects.
        import tutorial as _tutorial  # noqa: PLC0415
        _tutorial.main()


def init_cicadas(root: Path) -> None:
    cicadas = root / ".cicadas"
    cicadas.mkdir(exist_ok=True)
    (cicadas / "canon").mkdir(parents=True, exist_ok=True)
    (cicadas / "active").mkdir(exist_ok=True)
    (cicadas / "drafts").mkdir(exist_ok=True)
    (cicadas / "archive").mkdir(exist_ok=True)

    _save_default_json_if_missing(
        cicadas / "registry.json",
        {"schema_version": "2.0", "initiatives": {}, "branches": {}},
    )
    _save_default_json_if_missing(
        cicadas / "index.json",
        {"schema_version": "2.0", "entries": []},
    )
    _save_default_json_if_missing(
        cicadas / "config.json",
        {
            "project_name": root.name,
            "auto_worktrees": {
                "initiatives": False,
                "lightweight": False,
                "parallel_features": True,
            },
            "tracing": {
                "enabled": False,
                "endpoint": "http://localhost:4318/v1/traces",
                "service_name": "cicadas",
                "headers": {},
            },
        },
    )

    ensure_ignore_rules(root)

    print(f"Initialized Cicadas in {cicadas}")

    _install_hooks(root)


def _save_default_json_if_missing(path: Path, data: dict) -> None:
    if path.exists():
        return
    save_json(path, data)


def _install_hooks(root: Path) -> None:
    git_hooks_dir = root / ".git" / "hooks"
    if not git_hooks_dir.exists():
        print("Skipping hook installation: no .git/hooks directory found.")
        return

    for hook_src in _HOOKS_SRC.iterdir():
        if hook_src.suffix or not hook_src.is_file():
            continue
        hook_dst = git_hooks_dir / hook_src.name
        shutil.copy2(hook_src, hook_dst)
        hook_dst.chmod(hook_dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        print(f"Installed git hook: .git/hooks/{hook_src.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Initialize Cicadas in a project")
    parser.add_argument("--no-hints", action="store_true", help="Suppress next-step hints")
    parser.add_argument("--tutorial", action="store_true", help="Run the interactive tutorial after init (skip prompt)")
    parser.add_argument("--no-tutorial", action="store_true", help="Skip the tutorial prompt after init")
    parser.add_argument("--review-model", help="Model that reviews code, or 'auto'; saved in your user settings")
    parser.add_argument("--review-tool", help="Tool that runs `cicadas review`, when more than one is installed; saved in your user settings")
    args = parser.parse_args()

    root = get_project_root()
    first_run = _is_first_run(root)
    settings: dict[str, str] = {k: v for k, v in (("review_model", args.review_model), ("review_tool", args.review_tool)) if v is not None}
    # In an initialized project, saving a setting changes that setting only: init would also replace git hooks.
    settings_only: bool = bool(settings) and (root / ".cicadas" / "registry.json").exists()
    if not settings_only:
        init_cicadas(root)
    if settings:
        try:
            saved: Path = save_user_settings(settings)
        except (OSError, ValueError) as error:
            print(f"[ERR]  Review settings not saved: {error}")
            raise SystemExit(1) from error
        print(f"[OK]   Saved {', '.join(f'{k}={v}' for k, v in settings.items())} in {saved}")
    if settings_only:
        raise SystemExit(0)
    try:
        config = load_config()
    except Exception:
        config = {}
    print_hint([
        "Welcome to Cicadas! Start your first initiative.",
        '  Tell your agent: 💬 "Start an initiative called <name>"',
    ], args, config)

    if args.tutorial:
        import tutorial as _tutorial
        _tutorial.main()
    elif first_run and not args.no_tutorial:
        _offer_tutorial(root)
