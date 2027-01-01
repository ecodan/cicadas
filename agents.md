# Project Overview: Cicadas

This repository contains the official implementation of the **Cicadas Method**—a sustainable, spec-driven development methodology designed for high-velocity engineering.

## Headless mode (agents can drive)

When no human is present and the work is a tweak, bug or initiative with a written requirements file, run Emergence yourself with `cicadas headless`.

- Read `src/cicadas/headless/HEADLESS.md` first. Never ask a human; resolve every question by a preset, a recorded decision in `decisions.md`, or `headless escalate`.
- Loop: `headless next {name} --json`, write the document it names, `headless check {name} --json`; repeat until `drafting_complete`. Then stop.
- Exit codes: 0 ok, 3 check failed (fix and retry), 10 needs review (wait for approval), 20 blocked (questions in `questions.md`), 1 failed.
- The drafting agent never runs `decide`, `approve` or `kickoff`. Default policy is `enforce`: a clean run auto-approves, hard triggers (protected path, migration, new runtime dependency, directive, module overlap, reviewer block, unresolved findings, stale/missing verdict, unread document, sampling) always escalate, and soft signals only warn. `headless policy show|init|set` manages it. With commits enabled a run works in its own worktree; use the `workspace` path the commands return. Interactive mode is unchanged.

## 🔄 Dogfooding
Cicadas is both the **product** and the **process**. We use the Cicadas methodology (partitions, initiative branches, and spec amendments) to evolve and maintain this orchestrator. Every change to this codebase follows the same rigorous spec-to-code-to-canon flow it enables for others.

## 📂 Project Structure

### Source & Code
- **[src/](src/)**: The main source directory.
- **[src/cicadas/](src/cicadas/)**: Contains the core logic of the orchestrator, including the repo-local common CLI at `scripts/cicadas.py`, its command registry, lifecycle scripts (kickoff, branch, status, create_lifecycle, open_pr, review, emit_event, get_events, validate_skill, skill_publish, unarchive, tutorial), an interactive 7-step tutorial (`tutorial.py`) invoked on first `init` or any time via `cicadas tutorial`, a hint subsystem in `utils.py` (`hints_enabled`, `print_hint`) that prints next-step guidance after every lifecycle command, adaptive canon/bootstrap and targeted reconcile logic in `scripts/scan_repo.py`, `scripts/synthesize.py`, and `scripts/utils.py`, companion skills in `companions/` that install beside the main one (`cicadas-pr-prep` checks a branch before a PR), emergence instruction modules (the **standard start flow** for initiatives plus a deprecated legacy skill path in `emergence/start-flow.md`; a tweak or bug follows `operations/tweak-fix.md`; deprecated `skill-create.md` / `skill-edit.md` authoring docs retained for compatibility), and spec/canon templates including seeded slice packs for large/mega repos. The five core initiative templates now share compact front matter and section indexes so agents can restart from approved file-backed context.
- **[tests/](tests/)**: A comprehensive suite of unit and integration tests ensuring the reliability of the CLI scripts and orchestration logic, including `tests/test_templates.py` for the front matter contract and context-routing guidance.

### Agent & Methodology Memory
- **[.agents/](.agents/)**: Stores agentic configuration, including custom skills (like the `cicadas` skill itself) and automated workflows that guide the AI's behavior.
- **[.cicadas/](.cicadas/)**: The "Institutional Memory" of the project. This directory tracks active initiatives, holds the authoritative **Canon** (reverse-engineered from code), now including repo-scale metadata such as `repo.json`, `repo-tree.jsonl`, `repo-context.md`, and optional `canon/slices/` for larger repos, maintains the registry of partitions and signals, stores local worktree defaults in `config.json`.

## 📖 Further Reading
- **Root [README.md](README.md)**: High-level introduction, philosophy, and quick-start guide.
- **[src/cicadas/README.md](src/cicadas/README.md)**: Detailed technical breakdown of the orchestrator's architecture, directory structure, and operational formulas.

## 🧪 Testing Conventions

Tests live in `tests/` and are written in `unittest` style with real temporary filesystems and real git repos — **not mocks**. The suite is commonly run with `pytest`, but the testing bias stays the same: Cicadas scripts touch the filesystem and git directly, so mocking these layers hides the integration bugs that matter. Prefer real temp git repos (`tempfile.mkdtemp()` + `git init`) over `unittest.mock`. Mocks are acceptable only for pure logic with no I/O side-effects (e.g. string parsing).

---
_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
