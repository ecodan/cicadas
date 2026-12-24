# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Console entry point for the installed `cicadas` command.

The scripts are flat modules that import each other by bare name, and the CLI script is itself called cicadas.py,
so it is loaded by path under a private module name rather than imported (which would resolve to this package).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

SCRIPTS_DIR: Path = Path(__file__).resolve().parent / "scripts"


def _load_cli() -> ModuleType:
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location("_cicadas_cli_script", SCRIPTS_DIR / "cicadas.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {SCRIPTS_DIR / 'cicadas.py'}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    return int(_load_cli().main(argv) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
