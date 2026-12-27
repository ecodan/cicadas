# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Registry of coding-agent harnesses that can load the Cicadas skill (an Agent Skills folder).

Pure data and lookup helpers: no I/O. Path expansion (HOME, XDG_CONFIG_HOME, cwd) lives in install_skill.py.

A harness is ``supported`` only when its skills path was read on its vendor documentation page (``source_url``) on
``verified``. Everything else is ``experimental``: installable by explicit name, never selected by ``all`` or ``detected``.
"""

from __future__ import annotations

from dataclasses import dataclass

SUPPORTED: str = "supported"
EXPERIMENTAL: str = "experimental"
SELECTORS: tuple[str, ...] = ("all", "detected")
SHARED_NAME: str = "agents-shared"
VERIFIED_ON: str = "2026-12-24"


@dataclass(frozen=True)
class Harness:
    """One coding-agent harness and where it discovers skills."""

    name: str  # canonical --agent value
    label: str  # display name
    status: str  # SUPPORTED or EXPERIMENTAL
    user_dir: str | None  # relative to HOME (or XDG_CONFIG_HOME when user_base is "xdg")
    project_dir: str | None  # relative to the project root; None when the harness has no project skills folder
    source_url: str = ""  # vendor documentation page the paths were read from
    verified: str = ""  # ISO date the paths were checked against source_url
    user_base: str = "home"  # "home" or "xdg"
    aliases: tuple[str, ...] = ()  # extra accepted --agent names
    reads_user: tuple[str, ...] = ()  # other HOME-relative dirs this harness also scans (shadow detection)
    reads_project: tuple[str, ...] = ()  # other project-relative dirs this harness also scans
    detect_dirs: tuple[str, ...] = ()  # HOME-relative paths whose presence suggests the harness is installed
    detect_exes: tuple[str, ...] = ()  # executable names to look up on PATH
    legacy_user_dirs: tuple[str, ...] = ()  # HOME-relative skill folders older Cicadas versions wrote to
    legacy_rule_files: tuple[str, ...] = ()  # project-relative rule files older Cicadas versions wrote

    @property
    def is_supported(self) -> bool:
        return self.status == SUPPORTED


def _supported(name: str, label: str, user_dir: str | None, project_dir: str | None, source_url: str, **kw: object) -> Harness:
    return Harness(
        name=name, label=label, status=SUPPORTED, user_dir=user_dir, project_dir=project_dir, source_url=source_url, verified=VERIFIED_ON, **kw
    )  # type: ignore[arg-type]


def _experimental(name: str, label: str, user_dir: str | None, project_dir: str | None, **kw: object) -> Harness:
    return Harness(name=name, label=label, status=EXPERIMENTAL, user_dir=user_dir, project_dir=project_dir, **kw)  # type: ignore[arg-type]


@dataclass(frozen=True)
class ReviewLaunch:
    """How to start a second agent that can read the repository and change nothing.

    The argument list must keep the reviewed repository from steering the reviewer: no project instructions, hooks,
    settings or servers. An entry is added only after that was tried against a hostile repository.
    """

    argv: tuple[str, ...]  # the prompt goes on standard input
    model_flag: str
    verified: str  # ISO date the behaviour was tried
    unknown_model: str  # in the error output when the model name is not one of the tool's


REVIEW_LAUNCHES: dict[str, ReviewLaunch] = {
    "claude-code": ReviewLaunch(
        argv=(
            "claude", "-p", "--safe-mode", "--restricted", "--strict-mcp-config", "--tools", "Read,Grep,Glob",
            "--output-format", "json", "--no-session-persistence",
        ),
        model_flag="--model",
        verified="2026-12-27",
        unknown_model="unrecognized_model",
    ),
}


REGISTRY: tuple[Harness, ...] = (
    _supported(
        "claude-code",
        "Claude Code",
        ".claude/skills",
        ".claude/skills",
        "https://code.claude.com/docs/en/skills",
        aliases=("claude",),
        detect_dirs=(".claude",),
        detect_exes=("claude",),
    ),
    # Codex documents ~/.agents/skills (user) and .agents/skills (repo); ~/.codex/skills is not in its docs.
    _supported(
        "codex",
        "Codex",
        ".agents/skills",
        ".agents/skills",
        "https://learn.chatgpt.com/docs/build-skills",
        detect_dirs=(".codex",),
        detect_exes=("codex",),
        legacy_user_dirs=(".codex/skills",),
    ),
    # Gemini CLI reads ~/.agents/skills as an alias of ~/.gemini/skills and the alias wins on collision.
    _supported(
        "gemini-cli",
        "Gemini CLI",
        ".agents/skills",
        ".agents/skills",
        "https://geminicli.com/docs/cli/skills/",
        aliases=("gemini",),
        reads_user=(".gemini/skills",),
        reads_project=(".gemini/skills",),
        detect_dirs=(".gemini",),
        detect_exes=("gemini",),
    ),
    # OpenCode's own folder is primary; .claude and .agents are compatibility fallbacks.
    _supported(
        "opencode",
        "OpenCode",
        "opencode/skills",
        ".opencode/skills",
        "https://opencode.ai/docs/skills/",
        user_base="xdg",
        reads_user=(".claude/skills", ".agents/skills"),
        reads_project=(".claude/skills", ".agents/skills"),
        detect_dirs=(".config/opencode",),
        detect_exes=("opencode",),
    ),
    # Antigravity: ~/.gemini/config/skills is read by the App, CLI and IDE and takes precedence;
    # ~/.agents/skills is also read by the App and CLI (older Cicadas installs there remain valid).
    _supported(
        "antigravity",
        "Antigravity",
        ".gemini/config/skills",
        ".agents/skills",
        "https://antigravity.google/docs/skills.md",
        reads_user=(".agents/skills",),
        detect_dirs=(".gemini/antigravity", ".gemini/config"),
    ),
    _supported(
        SHARED_NAME,
        "Shared Agent Skills folder",
        ".agents/skills",
        ".agents/skills",
        "https://agentskills.io/client-implementation/adding-skills-support",
    ),
    # Cursor documents native skill folders, but its docs host only redirects off-site, so the page could not be read in full.
    _experimental(
        "cursor",
        "Cursor",
        ".cursor/skills",
        ".cursor/skills",
        source_url="https://cursor.com/docs/skills",
        reads_user=(".agents/skills", ".claude/skills", ".codex/skills"),
        reads_project=(".agents/skills", ".claude/skills", ".codex/skills"),
        detect_dirs=(".cursor",),
        detect_exes=("cursor",),
        legacy_rule_files=(".cursor/rules/cicadas.mdc",),
    ),
    _experimental("rovodev", "Rovo Dev", ".rovodev/skills", None, detect_dirs=(".rovodev",)),
    _experimental("windsurf", "Windsurf", ".codeium/windsurf/skills", ".windsurf/skills", detect_dirs=(".codeium/windsurf",)),
    _experimental("goose", "Goose", "goose/skills", ".goose/skills", user_base="xdg", detect_dirs=(".config/goose",), detect_exes=("goose",)),
    _experimental("cline", "Cline", ".cline/skills", ".cline/skills", detect_dirs=(".cline",)),
    _experimental("roo-code", "Roo Code", ".roo/skills", ".roo/skills", detect_dirs=(".roo",)),
    _experimental("kiro", "Kiro", ".kiro/skills", ".kiro/skills", detect_dirs=(".kiro",), detect_exes=("kiro",)),
    _experimental("junie", "Junie", ".junie/skills", ".junie/skills", detect_dirs=(".junie",)),
    _experimental(
        "copilot",
        "GitHub Copilot",
        ".copilot/skills",
        ".github/skills",
        reads_project=(".claude/skills", ".agents/skills"),
        detect_dirs=(".copilot",),
    ),
    _experimental("amp", "Amp", "agents/skills", ".agents/skills", user_base="xdg", detect_exes=("amp",)),
)


def all_names() -> tuple[str, ...]:
    """Canonical names of every registry entry, in registry order."""
    return tuple(h.name for h in REGISTRY)


def supported() -> tuple[Harness, ...]:
    """Entries confirmed by vendor documentation, in registry order."""
    return tuple(h for h in REGISTRY if h.is_supported)


def supported_names() -> tuple[str, ...]:
    return tuple(h.name for h in supported())


def find(name: str) -> Harness | None:
    """Look up an entry by canonical name or alias."""
    for h in REGISTRY:
        if name == h.name or name in h.aliases:
            return h
    return None


def resolve_selection(requested: list[str]) -> tuple[list[Harness], list[str]]:
    """Map requested names or aliases to entries, keeping order and dropping repeats.

    Returns (entries, unknown_names). Selectors (``all``, ``detected``) are the caller's job; they are reported as unknown here.
    """
    out: list[Harness] = []
    unknown: list[str] = []
    for n in requested:
        h = find(n)
        if h is None:
            unknown.append(n)
        elif h not in out:
            out.append(h)
    return out, unknown
