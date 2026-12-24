# Global install: one command, every coding agent

## Problem
Cicadas is installed per project by `install.sh`, which downloads the skill into `.cicadas-skill/cicadas/` and symlinks it into agent folders. Maintainers also point `~/.claude/skills/cicadas` at a source checkout. Neither scales: there is no `cicadas` command on PATH, every skill instruction spells out `python {cicadas-dir}/scripts/cicadas.py`, and each agent must be wired up by hand in each project.

## Goal
A person with nothing installed runs two commands once per machine, then `cicadas init` once per project, and every supported coding agent can use Cicadas:

    pipx install git+https://github.com/ecodan/cicadas     (or: uv tool install ...)
    cicadas install-skill --agent all

## Requirements
1. **Installable package.** `pip`, `pipx` and `uv tool` installs of this repository build a wheel with a build backend and expose a `cicadas` console command that behaves exactly like `python src/cicadas/scripts/cicadas.py` today (all existing subcommands, including `headless`). The wheel contains the whole skill: `SKILL.md`, `implementation.md`, `emergence/`, `templates/`, `rubrics/`, `headless/`, `hooks` and the scripts. It does not contain `tests/`, `evals/` or `.cicadas/`. The existing scripts keep working when run directly from a checkout.
2. **`cicadas install-skill` command.** `cicadas install-skill --agent <list|all> [--link] [--update] [--dest DIR] [--dry-run] [--json]` installs the bundled skill into each agent's user-level skills folder:
   - `claude-code`: `~/.claude/skills/cicadas`
   - `codex`: `$CODEX_HOME/skills/cicadas`, default `~/.codex/skills/cicadas`
   - `antigravity`: `~/.agents/skills/cicadas`
   - `rovodev`: `~/.rovodev/skills/cicadas`
   - `cursor` has no user-level skills folder, so it requires `--project` and writes `.cursor/rules/cicadas.mdc` in the current project (a copy of `SKILL.md`), as `install.sh` does today.
   By default it copies the skill and writes a `.cicadas-install.json` stamp (version, source). `--link` makes a symlink instead. Re-running is idempotent. `--update` replaces an older copy; without it an existing different install is left alone and reported. An existing symlink or directory the command did not create is never overwritten without `--force`. Honors `HOME` and `CODEX_HOME`. Unknown agent names exit 1 and list the supported ones. Exit 0 on success.
3. **`cicadas install-skill --uninstall`** removes only installs that carry the stamp.
4. **Location-independent instructions.** `SKILL.md` and `HEADLESS.md` gain a short note near the top: when the `cicadas` command is on PATH, run `cicadas <subcommand>` wherever the docs show `python {cicadas-dir}/scripts/cicadas.py <subcommand>`. Existing instructions are not rewritten. `validate-skill src/cicadas` still passes and the headless marker test still passes (updated only as needed for the new note).
5. **`cicadas --version`** prints the package version, read from package metadata with a fallback for source checkouts.
6. **Documentation.** README gets a first-project quick start (install, install-skill, init, start an initiative, headless pointer) placed before the current Installation section. `install.sh` stays and is described as the per-project alternative. `release-notes.md` records the change. Version becomes 1.3.0 in `pyproject.toml` and README.
7. **Out of scope:** publishing to PyPI, changing any existing command's behavior, rewriting the script imports into a deep package layout beyond what the console command needs.

## Acceptance
- In a clean temporary virtualenv, installing the built wheel puts a working `cicadas` on PATH: `cicadas --version` prints 1.3.0 and `cicadas status` works inside a fresh git repository after `cicadas init`.
- With `HOME` pointed at an empty temporary directory, `cicadas install-skill --agent claude-code,codex` creates both skill folders each containing `SKILL.md`, `emergence/`, `rubrics/`, `headless/` and the stamp; a second run changes nothing; `--uninstall` removes them.
- `cicadas install-skill --agent bogus` exits 1.
- `cicadas headless configure` still works from the installed command.
- The full existing test suite passes plus new tests for install-skill and the packaged wheel contents (real temp directories, no mocks).
