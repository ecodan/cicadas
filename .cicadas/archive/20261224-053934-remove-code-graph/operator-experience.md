---
summary: "Operator-facing change is subtractive: `cicadas graph ...` subcommands disappear (standard unknown-command error), and graph shortcut/section text is removed from agent prompts, SKILL.md and docs. All other commands, output and workflows are unchanged; routing is canon-first."
phase: "ux"
when_to_load:
  - "When checking which CLI, prompt, or doc surfaces change and how removal is communicated."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/command_registry.py"
  - "src/cicadas/SKILL.md"
  - "release-notes.md"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Accessibility and Readability"
---

# Operator Experience: remove-code-graph

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** Maintainers and agents keep working exactly as before using canon-first routing, with a clear, honest note that the graph is gone.

**Constraints:**
- No behavior change to any non-graph command, output, or agent workflow.
- No deprecation shim: removed commands fail with the standard unknown-command error.
- Release notes must tell vendored-install users to delete stale files by hand.

## Affected Surfaces

| Surface | Change | Compatibility Notes |
|---------|--------|---------------------|
| `cicadas graph <subcommand>` (build, search, route, area, neighbors, callers, callees, tests, signature-impact, tail, watch, usage, eval, doctor, status) | Removed | Breaking; v1.1.0 release note. No known users |
| `cicadas --help` | `graph` no longer listed | `scan-repo` stays |
| `SKILL.md` graph section and routing step | Removed / reworded to canon-first | Routing guidance otherwise unchanged |
| Emergence prompts (`bug-fix`, `clarify`, `tweak`) | Graph bullets removed | None |
| `routing-guide.md`, `area-map.md` templates | Graph shortcuts removed | None |
| Docs, README, CLAUDE.md | Graph sections/examples removed | Historical release notes untouched |
| `release-notes.md` | New v1.1.0 Removals entry | Includes manual-cleanup note |

## Operator Flows

### Flow 1: Branch-start routing (agent)

1. Agent starts a branch or Clarify and reloads `canon/summary.md`, spec front matter, and routing guides.
2. Agent uses canon-first routing and targeted code reads (no graph step is offered).
3. Work proceeds identically to the previous no-graph fallback.

**Alternate path:** If a project still has a stale `graph*.py` in a vendored copy, it is simply unused; `cicadas graph` is unknown in the new registry.

### Flow 2: Maintainer upgrade of a vendored install

1. Run `install.sh --update`.
2. Read the v1.1.0 release note.
3. Manually delete `scripts/graph*` and `scripts/graph_extract/` under the vendored copy.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Start** | `cicadas graph build` after upgrade | Standard unknown-command error and usage |
| **Success** | `cicadas --help` | Command list without `graph`; `scan-repo` present |
| **Warning** | Stale vendored `graph*` files | Nothing at runtime; release note explains cleanup |
| **Error** | None new | n/a |

## Copy and Message Guidelines

- Release-note wording: "Removed the optional code graph and tree-sitter extras. Canon-first routing is unchanged; `scan-repo` and canon slices are retained. Vendored installs: delete `scripts/graph*` and `scripts/graph_extract/` manually (`install.sh --update` never deletes files). Recover the old code via tag `pre-graph-removal`."
- Do not add replacement text to prompts that mentions the graph; just delete.

## Accessibility and Readability

- **Terminal readability:** No new output.
- **Screen reader / editor readability:** Not applicable; docs lose sections, headings otherwise unchanged.
- **Machine readability:** `--help` output stays plain text; tests assert on remaining commands.
