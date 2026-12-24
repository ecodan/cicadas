# Decisions

- kind: assumption — The build backend is not specified in the source; it will be chosen in Tech Design (a standard PEP 517 backend such as hatchling or setuptools).
- kind: assumption — The `--force` flag mentioned in the install-skill rules is part of the command even though it is absent from the listed synopsis, plus a `--project` flag for cursor and `--uninstall`.
- kind: assumption — The new subcommand name is `install-skill`, registered via command_registry.py like other subcommands.
- kind: dependency — A PEP 517 build backend is needed to build the wheel; no new runtime dependency.
- kind: assumption — Build backend is hatchling (ADR-2); it is a build-time-only dependency.
- kind: dependency — hatchling added to build-system.requires; no new runtime dependency.
- kind: assumption — `src/cicadas/` gains `__init__.py` and `_cli.py` so it is an importable package; scripts stay flat modules, supporting the non-goal of no deep package refactor.
- kind: assumption — `--link` symlinks are owned/uninstallable only when they point at the current source directory, since a symlink cannot carry a stamp.
- kind: assumption — `package_version()` lives in `scripts/utils.py` (owned by the packaging partition) rather than `install_skill.py`, so both partitions share one helper without file conflicts; tech-design interface sketch is illustrative.
- kind: assumption — Under `--agent all`, cursor is skipped with a note unless `--project` is given, so the documented two-command flow does not error.
