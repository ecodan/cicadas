# Decisions

- kind: scope — Orca (both stablyai/orca and okikorg/orca-harness) is out of scope per the Builder's instruction after intake; requirements.md still mentions it and is left unedited to preserve the intake hash. Treated as a non-goal.
- kind: assumption — Antigravity current global path is ~/.gemini/config/skills with workspace .agents/skills; legacy ~/.gemini/antigravity/skills kept as an explicit secondary target. Sources conflict.
- kind: assumption — Harnesses not confirmed by vendor docs (Windsurf, Goose, Cline, Roo Code, Kiro, Junie, Copilot, Amp) ship as experimental and are excluded from `--agent all`.
- kind: assumption — Doctor is delivered as an install-skill flag (or subcommand) in the same module, not a new top-level command, to keep the change in one module.
- kind: other — Initial research confirmed Gemini CLI and OpenCode from vendor docs. During drafting, Codex (learn.chatgpt.com/docs/build-skills: user path ~/.agents/skills, repo .agents/skills, admin /etc/codex/skills) and Cursor (cursor.com/docs/skills: .cursor/skills and ~/.cursor/skills) were also confirmed; the Cursor details came from search-result excerpts of the official page, not a full page read, so re-verify during implementation.
- kind: scope — Cursor's rule-file install is retired in favor of native skills; Codex's ~/.codex/skills becomes a legacy location. Both change existing behavior and need a migration note in release notes.
- kind: migration — Existing installs at ~/.codex/skills and .cursor/rules/cicadas.mdc are reported by doctor and migrated only through an explicit command, never silently.
