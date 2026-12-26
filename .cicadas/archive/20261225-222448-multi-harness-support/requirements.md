# Requirements: Multi-harness skill installation

## Problem

`cicadas install-skill` (`src/cicadas/scripts/install_skill.py`) supports 4 user-level targets
(`claude-code`, `codex`, `antigravity`, `rovodev`) plus `cursor` as a project-level rule. Many more coding
agent harnesses now read the open Agent Skills format (a directory with `SKILL.md`), and several have newer
orchestrators/harnesses (for example Orca) that must also be able to use Cicadas. We are also not confident the
current four targets are correct.

## Research findings (from 2026-12-24; secondary sources conflict, so every path must be re-verified against vendor docs)

Convention (agentskills.io "adding skills support"): clients scan project `<project>/.<client>/skills/` and
`<project>/.agents/skills/`, and user `~/.<client>/skills/` and `~/.agents/skills/`. Project-level overrides
user-level. `.agents/skills/` is the cross-client interoperability path.

| Harness | Project | User | Confidence |
|---|---|---|---|
| Claude Code | `.claude/skills` | `~/.claude/skills` | high |
| Gemini CLI | `.gemini/skills`, alias `.agents/skills` (alias wins) | `~/.gemini/skills`, alias `~/.agents/skills` | high (vendor docs) |
| OpenCode | `.opencode/skills`, also `.claude/skills`, `.agents/skills` | `~/.config/opencode/skills`, also `~/.claude/skills`, `~/.agents/skills` | high (vendor docs) |
| Antigravity | `.agents/skills` (legacy `.agent/skills`) | `~/.gemini/config/skills` (CLI/2.0), legacy `~/.gemini/antigravity/skills`, `~/.gemini/antigravity-cli/skills` | low: docs disagree and users report the legacy global path is not read |
| Codex | `.agents/skills` (to verify) | `~/.codex/skills` and/or `~/.agents/skills` (to verify) | unverified: vendor page redirected |
| Cursor | `.cursor/skills` (since 2.4, to verify), `.cursor/rules/*.mdc` | to verify | unverified |
| GitHub Copilot | `.github/skills`, `.github/copilot/skills`, `.agents/skills`, `.claude/skills` (sources conflict) | `~/.copilot/skills` | low |
| Windsurf | `.windsurf/skills` | `~/.codeium/windsurf/skills` | medium |
| Amp | `.agents/skills` | `~/.config/agents/skills` or `~/.config/amp/skills` | low |
| Goose | `.goose/skills` | `~/.config/goose/skills` | medium |
| Cline, Roo Code, Kiro, Junie | `.cline/skills`, `.roo/skills`, `.kiro/skills`, `.junie/skills` | `~/.cline/skills`, `~/.roo/skills`, `~/.kiro/skills`, `~/.junie/skills` | medium |
| Rovo Dev | currently `~/.rovodev/skills` | currently installed there | unverified |

Orca (ambiguous name, two real candidates):
- `stablyai/orca`: a desktop/mobile/remote app that runs fleets of existing CLI agents (Claude Code, Codex, Cursor,
  OpenCode, Grok, others) in separate workspaces. It wraps other CLIs and documents no skills path of its own, so
  Cicadas support there means the underlying agents' skill directories (and possibly worktree-aware behavior).
- `okikorg/orca-harness` ("Orcacode", orcapods.ai): a Rust terminal coding agent that supports Agent Skills and
  project `AGENTS.md`. Exact paths are undocumented in its README (docs at orcapods.ai/orcacode/docs).
Resolution needed: confirm which Orca the Builder means; support both by the rules above if cheap.

## Known defects in the current implementation (verify each, fix if confirmed)

1. Cursor install copies `SKILL.md` verbatim to `.cursor/rules/cicadas.mdc`. Skill frontmatter is not valid rule
   frontmatter (`description`, `globs`, `alwaysApply`), and scripts/templates are not installed, so the rule's
   relative `scripts/` references cannot resolve. Cursor now supports native skills, which may replace this.
2. `antigravity` targets `~/.agents/skills`, which is the generic shared path, not an Antigravity-specific one,
   and may miss Antigravity's documented global path.
3. `codex` targets `~/.codex/skills`; Codex may primarily read `.agents/skills`.
4. `rovodev` path is unverified.
5. Installing the same skill into several agents that all read `~/.agents/skills` creates duplicate or shadowed
   skills (name collision warnings).
6. Targets are hard-coded in `resolve_targets`; adding a harness means editing code in several places.

## Goals

1. A data-driven registry of harness targets (name, user path, project path, install kind, aliases, shared-path
   group, verification date/source), replacing the hard-coded dict.
2. Install support for every harness in the table above that vendor docs confirm, plus a generic
   `agents-shared` target for `~/.agents/skills` and project `.agents/skills`, so unknown or future harnesses that
   follow the convention work with no code change.
3. Project-scope installs for all harnesses (`--project`), not only Cursor, because project skills travel with the repo.
4. Correct Cursor support (native skills if verified; otherwise a valid `.mdc` rule with proper frontmatter that
   points to an installed skill directory).
5. Avoid duplicate installs: when several selected agents resolve to the same directory, install once and report
   all agents served; `--agent all` must not create collisions.
6. Detection: `install-skill --detect` lists which harnesses appear installed on this machine (config dirs or
   binaries on PATH) and `--agent detected` installs only for those.
7. Orca support per the research above (guidance in docs, not an installer for the app itself, unless Orcacode
   documents its own skills path).
8. `cicadas doctor`-style verification: report for each target whether the install is present, current, and
   whether another copy elsewhere shadows it.
9. Docs: README, `src/cicadas/README.md`, HOW-TO and release notes list supported harnesses with the verified path
   and the verification date.

## Non-goals

- Do not change the skill's own content or lifecycle behavior.
- Do not install by writing to a harness's config files beyond its skills/rules directory.
- No network access at install time; path verification is a development-time activity recorded in the registry.

## Constraints

- Keep `install-skill` flags and exit codes backward compatible for the existing five agent names.
- Real-filesystem tests (no mocks) using temp HOME and project dirs; extend `tests/` for each target, dedupe,
  detect, project scope, and uninstall.
- Python type hints and top-of-file imports; `ruff check` clean.

## Acceptance criteria

- `cicadas install-skill --agent <name>` works for each supported harness in both user and `--project` scope,
  verified by tests on temp directories.
- `--agent all` installs each distinct directory exactly once and reports which agents share it.
- Each registry entry cites a vendor doc URL and verification date; entries without vendor confirmation are
  marked `experimental` and excluded from `all`.
- Cursor output is valid for Cursor per its docs.
- Existing install-skill tests still pass.

## Open questions (record as assumptions, do not block)

- Which Orca does the Builder mean? Assume both candidates, document `stablyai/orca` as an orchestrator over
  supported CLIs and `orca-harness` as a skills-reading harness.
- Antigravity global path: assume `~/.gemini/config/skills` for current versions and keep legacy as a secondary target.
