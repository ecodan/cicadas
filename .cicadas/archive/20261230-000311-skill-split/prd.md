---
summary: "Split src/cicadas/SKILL.md (about 13,600 tokens, 7,342 words on origin/master 3c21348) into a core of about 3,000 tokens that holds every guardrail and hard stop, plus per-activity files that agents open when a task needs them. No rule is dropped or weakened; duplicates merge; the proposed removals are listed separately for the owner. The reason is reliability after compaction (one real session lost the Guardrails and everything after 'Complete a Feature Branch' at 20,000 characters), with a small cost saving."
phase: "clarify"
when_to_load:
  - "When deciding what the agent must read for a given activity, or whether a rule has moved."
  - "When reviewing the split's equivalence proof or the proposed removals."
depends_on:
  - "PR #42 (PRD requirement-id fix) is merged to origin/master (fc3dbcb). Done."
  - "PR #43 (spec-template cleanup) is merged to origin/master (10fa04d). Done."
modules:
  - "src/cicadas/SKILL.md and new src/cicadas/operations/ and src/cicadas/reference/"
  - "src/cicadas/scripts/validate_skill.py, install_skill.py, tools/tuner/collect.py"
  - "tests/test_templates.py, test_install_skill.py, test_packaging.py, test_pr_prep.py, test_tuner.py, test_version_consistency.py"
  - "src/cicadas/implementation.md, src/cicadas/headless/HEADLESS.md, README.md, CLAUDE.md, docs/"
index:
  goals: "## Goals"
  requirements: "## Requirements"
  open_decisions: "## Decisions for the owner"
---

# PRD: Split SKILL.md into a core and per-activity files

## Why

- Review finding 4: `SKILL.md` is 7,296 words over 675 lines (measured on origin/master: 54,384 bytes, 7,342 words, about 13,600 tokens at 4 characters per token).
- Compaction: a session's invoked-skill copy was cut at 20,000 characters, after "Complete a Feature Branch". Completion, Reflect and every Guardrail were lost (transcript `a4dd0244`, verified by its owner's sessions).
- Cost: `SKILL.md` stays in context for every call after it loads. Measured by master A on its session logs: at most about 5% of cache reads. The saving is small (see the tech design). The main reason is reliability.

## Goals

1. Put every hard stop and guardrail in a core that stays small enough to survive compaction (about 3,000 tokens).
2. Move procedure into per-activity files that an agent opens when the task needs them.
3. Change no rule's meaning silently. Every rule has a destination; the only changes are the listed merges and removals.
4. Stay harness- and model-neutral. Stdlib only, no new runtime dependency.

## Non-goals

- No `cicadas next` or step-lookup command. The Builder put it on hold.
- No fresh-context work (the Long Sessions thread). It is parked.
- No change to Emergence content, templates, rubrics or headless drafting. Those were PR #42 and PR #43, both merged.
- No paid eval run in this initiative. Its cost is described as an option.

## Requirements

**FR-1 Core size.** The core `SKILL.md` is at most 12,000 characters (about 3,000 tokens at 4 characters per token).
Acceptance: a deterministic test measures it and fails above the cap.

**FR-2 Core content.** The core holds, in this order: the frontmatter and its path note, the principles, the Guardrails (all ten, unchanged), the hard stops and the autonomy table, the branch model, the routing table (which file to read for which activity), and the one-line rules for Reflect, reset and the Open PR stop.
Acceptance: the test lists each hard-stop anchor and checks it is in the core file.

**FR-3 Per-activity files.** Procedure moves to `operations/start.md`, `operations/feature.md`, `operations/completion.md`, `operations/tweak-fix.md`, `operations/handoff.md` and `operations/events.md`. The CLI table, builder commands and directory tree move to `reference/cli.md`.
Acceptance: each file starts with front matter that says when to read it; the routing table names every file.

**FR-4 No silent loss.** Every rule in origin/master `SKILL.md` appears in its mapped destination, or is listed in the removal table in the tech design and approved by the owner.
Acceptance: a manifest of rule anchors (exact phrases copied from origin/master) is checked against the shipped files.

**FR-5 Pointers resolve.** Every `operations/`, `reference/`, `{cicadas-dir}/...` path and every `[Builder gate: id]` marker in shipped instructions resolves to a shipped file or a HEADLESS.md row.
Acceptance: a deterministic test; the gate check covers `operations/` as well as `SKILL.md` and `emergence/`.

**FR-6 Dependents follow the move.** The wheel, the installer, the tuner's instruction list, the validator, the docs and the tests that read SKILL.md are updated. The existing tests pass after their assertions move to the file that now holds each text.
Acceptance: `python3 -m unittest discover -s tests/` passes; `tests/test_packaging.py` finds `operations/` in the wheel.

**FR-7 Single-file harnesses.** A harness that copies only one file (Cursor's `.cursor/rules/cicadas.mdc`) gets a bundle that contains the core and every operations file, so it does not lose procedure.
Acceptance: an install test checks that the bundle contains every rule anchor.

**FR-8 Measured estimates.** The tech design gives token estimates per activity path, from a script that counts characters of the files each path loads.
Acceptance: the script is deterministic; its output is pasted into the tech design.

**FR-9 Owner fixes stated, not hidden.** Two drift fixes are part of the split and listed as changes: `signal.py` becomes `signalboard.py` (SKILL.md line 547), and the lightweight path names the code and security reviews that Guardrail 5 already requires.
Acceptance: both appear in the change list in the tech design, and the owner approves them.

## Decisions for the owner

See the tech design, section "Decisions for the owner". Each has a recommendation.
