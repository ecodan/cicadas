# Product Overview

> Canon document. Updated by the Synthesis agent at the close of each initiative.

## What This Is

Cicadas is a sustainable **spec-driven development (SDD)** methodology and toolset designed for human-AI pairing. It treats specifications (PRDs, designs, task lists) as disposable, expiring inputs and ensures the codebase remains the single source of truth.

## Why It Exists

Standard development processes often lead to "documentation rot" or "unplanned work" where code and specifications diverge. Cicadas fixes this by:
1.  **Enforcing Upfront Planning**: No code is written without a reviewed task list.
2.  **Checking Against the Request**: Specs travel one way. They steer unbuilt work and are never rewritten to match finished code; a change is recorded as an amendment, and the finished work is checked against the original request.
3.  **Reverse-Engineering Memory**: Permanent documentation (Canon) is synthesized from the code at the end of an initiative, rather than maintained manually.

---

## Users & Journeys

### AI-Ready Developer — The Builder

**Who they are:** A software engineer who utilizes agentic AI to build and maintain high-quality systems. They care about velocity, correctness, and minimizing "lore" hidden in Slack or brains.

**Their journey:** They begin by clarifying an idea into a PRD, drafting technical designs, and slicing work into registered feature branches. They guide implementation agents through a rigorous outer loop of development.

**Key needs:**
- Clear, unambiguous specs for agents.
- Conflict detection across parallel feature branches.
- Low-friction workflows for simple fixes and tweaks.

---

## Core Features (Current)

| Feature | Description | Status |
|---------|-------------|--------|
| **Standard Initiative** | Full 5-document spec suite (PRD, UX, Tech, Approach, Tasks) for complex features. | Shipped |
| **Lightweight Paths** | Streamlined workflows for bugs (`fix/`) and tweaks (`tweak/`) using single branches and minimal specs (`buglet.md`, `tweaklet.md`). | Shipped |
| **Orchestrator CLI** | Automated scripts for kickoff, branching, status tracking, signaling, and archiving. | Shipped |
| **Lifecycle & PRs** | Per-initiative `lifecycle.json` (PR boundaries + steps), `create_lifecycle.py`, `open_pr.py`, status merge detection (git-based); host-agnostic. | Shipped |
| **Synthesis** | Automated generation of Canon documentation from code and expired specs. | Shipped |
| **Signaling** | Asynchronous coordination between parallel branches via a central registry. | Shipped |
| **Installer** | One-command installation with Python 3.11+ check, GitHub archive distribution, agent integration setup (`claude-code`, `cursor`, `antigravity`, `rovodev`), and `--update` workflow. | Shipped |
| **Multi-harness skill install** | `cicadas install-skill` installs the skill into any coding agent that reads Agent Skills folders: six vendor-confirmed harnesses (Claude Code, Codex, Gemini CLI, OpenCode, Antigravity, shared `.agents/skills`) plus experimental ones named explicitly (Cursor, Rovo Dev, Windsurf, Goose, Cline, Roo Code, Kiro, Junie, Copilot, Amp). Supports project scope, `--detect`, `--doctor [--strict]` and `--uninstall --legacy`. | Shipped |
| **Code Review** | Optional agent operation for spec-anchored evaluation of code diffs. Covers task completeness, architectural conformance, security (OWASP), correctness bugs, and code quality. Produces an ephemeral advisory report with tiered findings and a merge verdict. Supports feature, fix, and tweak branches. | Shipped |
| **Amendments and Final Check** | Kickoff saves the approved specs. `cicadas amend` records a change beside the original wording. Before the PR a reviewer, ideally a different model with a fresh context, compares the code with the original request. `open-pr` refuses a silent edit or an unmet requirement. No step needs a human. | Shipped |
| **Clarify Intake** | At Clarify start, the Builder can choose Q&A (interactive), Doc (`drafts/{initiative}/requirements.md`), or Loom (`drafts/{initiative}/loom.md`); the agent fills the PRD from the doc or transcript. | Shipped |
| **Compact Context Contract** | Core initiative specs now include machine-readable front matter (`summary`, `modules`, `depends_on`, `index`) so agents can reload approved context from the spec files themselves instead of re-reading full drafting threads. | Shipped |
| **Context Reset Workflow** | Cicadas now documents Branch Reset, Phase Reset, and Partition Reset rules that re-anchor agents on `canon/summary.md`, spec front matter, and indexed sections first. Hosts may clear or compact context opportunistically, but file-backed state remains authoritative. | Shipped |
| **Template Contract Verification** | `tests/test_templates.py` verifies the front matter contract, Clarify's front matter refresh guidance, and the branch-start routing cue in `canon-summary.md`. | Shipped |
| **Opt-In Distributed Tracing** | OpenTelemetry instrumentation across the lifecycle CLI (kickoff, branch, archive, emit-event, every `cicadas` subcommand) produces a single linked trace per initiative, exported via OTLP HTTP to any compatible backend (Jaeger, Phoenix, Arize, etc.). Disabled by default; enabled via `tracing.enabled` in `.cicadas/config.json`. Requires no runtime dependency when off — falls back to a no-op tracer when the SDK is absent or tracing is disabled. | Shipped |

### Global install

One install per machine (`pipx`/`uv tool`) plus `cicadas install-skill --agent all` makes Cicadas available to every vendor-confirmed coding agent; each project then runs `cicadas init`. `--agent detected` installs for harnesses found on the machine, `--project` installs into the repo instead, and `--doctor` reports installs that are outdated, shadowed or left at legacy locations. Experimental harnesses are skipped by `all` and installed only when named.

### Headless mode

Agents can run Emergence with no human actors via `cicadas headless`, for tweaks, bugs and product, technical or mixed initiatives. A CLI-owned run state machine walks the drafting agent through each document; per-document rubrics (deterministic plus judged) and an independent reviewer verdict feed a policy-driven `decide` that auto-approves or escalates. The shipped default policy is `enforce`: clean runs auto-approve, while risky ones (protected paths, migrations, new runtime dependencies, suspected directives, module overlap, reviewer blocks, unread documents, and a 5% random sample) always wait for a human. Softer signals such as many assumptions or low confidence only warn, and warnings show in `status`, `verify` and `escalation.md`. Users inspect and tune the policy with `cicadas headless policy show|init|set`; a `escalate_all` profile sends every run to an approver. Nothing about eval results or file hashes is the user's problem at runtime. `kickoff` refuses headless work without an approval for the current spec-set hash.

**Key decisions:** (1) enforce is the default, not an opt-in earned per project, because a default that escalates everything makes headless mode pointless; (2) runtime acceptance (policy, skill and engine hashes, `acceptance_thresholds`) was removed because it made users carry a maintainer's burden; (3) the evals are advisory maintainer tooling, not a release gate, and Cicadas stays neutral about harness and model.

## Out of Scope (Intentional)

- **CI/CD Management** — Cicadas manages the *development* lifecycle and specifications; it does not replace deployment pipelines.
- **Project Management UI** — Cicadas lives in the terminal and filesystem; it is not a Jira/Linear replacement.
- **Package Manager Distribution** — Installer uses GitHub archive URL directly; npm/pip/homebrew distribution is future scope.

---

## Success Criteria

- **Nothing Moves Silently**: Every difference between the original request and what was built is listed in the report and the pull request, with its reason and approver, or as unrecorded.
- **Reduced Friction**: Bug fixes and tweaks move from draft to merge in < 50% of the time required for a standard initiative.
- **Zero-Friction Install**: `curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash` works in any fresh git repository in under 60 seconds.

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
