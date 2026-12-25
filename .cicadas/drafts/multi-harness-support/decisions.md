# Decisions

- kind: scope — Orca (both stablyai/orca and okikorg/orca-harness) is out of scope per the Builder's instruction after intake; requirements.md still mentions it and is left unedited to preserve the intake hash. Treated as a non-goal.
- kind: assumption — Antigravity current global path is ~/.gemini/config/skills with workspace .agents/skills; legacy ~/.gemini/antigravity/skills kept as an explicit secondary target. Sources conflict.
- kind: assumption — Harnesses not confirmed by vendor docs (Windsurf, Goose, Cline, Roo Code, Kiro, Junie, Copilot, Amp) ship as experimental and are excluded from `--agent all`.
- kind: assumption — Doctor is delivered as an install-skill flag (or subcommand) in the same module, not a new top-level command, to keep the change in one module.
- kind: other — Initial research found Gemini CLI and OpenCode confirmed by vendor docs; Codex and Cursor vendor pages redirected during research and were not read.
