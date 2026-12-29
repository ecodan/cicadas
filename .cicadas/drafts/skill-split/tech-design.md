---
summary: "Core SKILL.md (about 2,300 to 2,600 tokens, cap 3,000) holds the guardrails, hard stops, branch model and a routing table. Six activity files and reference/cli.md hold the procedure. Equivalence is proven by a deterministic rule-anchor manifest, a pointer and gate check, and the existing suite with the assertions that read SKILL.md moved to the file that now holds them. Per-path saving is about 70% of skill context for one activity and about 30% for a whole initiative in one session; the cost saving is small (about 1 to 1.5% of total spend). The main gain is that guardrails survive compaction."
phase: "tech"
when_to_load:
  - "When moving any section of SKILL.md, or checking where a rule now lives."
  - "When changing an installer, validator, tuner, packaging or test that reads SKILL.md."
  - "When verifying the equivalence checks or the token estimates."
depends_on:
  - "prd.md"
modules:
  - "src/cicadas/SKILL.md, src/cicadas/operations/*.md, src/cicadas/reference/cli.md"
  - "src/cicadas/scripts/validate_skill.py, install_skill.py, harness_registry.py"
  - "tools/tuner/collect.py"
index:
  layout: "## Proposed layout"
  section_map: "## Section map of origin/master SKILL.md"
  removals: "## Proposed removals (owner decides)"
  dependents: "## Everything that depends on SKILL.md"
  equivalence: "## Equivalence proof"
  estimates: "## Token estimates"
  risks: "## Risks and rollback"
---

# Tech design: split SKILL.md

Base: `origin/master` at `3c21348` (PR #41). Local `master` in the main checkout is 210 commits behind and was not used. Every number below was measured on that commit or is derived from those measurements, as stated.

## Method and limits

- **Size estimate**: characters divided by 4, the same basis master A used. Real tokens vary by about 15%. No tokenizer is installed; the estimates are not a model's own count.
- **Measured**: every `##` and `###` section of origin/master `SKILL.md` (character and word counts, listed in the map).
- **Estimated**: the core, which is not written yet. Its size is the sum of the parts it keeps verbatim plus the new routing text, each counted by the same method.
- **Not measured**: agent behaviour. Whether an agent opens the right file is an eval question, and this design does not run one.

## Proposed layout

```
src/cicadas/SKILL.md                 core, the only file every harness must load
src/cicadas/operations/
  start.md          Emergence, kickoff, bootstrap, prune
  feature.md        feature branches, Reflect, amendments, code review, Before Opening a PR, complete a feature
  completion.md     final check, canon, archive, report, merge, cleanup
  tweak-fix.md      lightweight paths and escalation
  handoff.md        directive checkpoints, context reset, resuming
  events.md         signals, event log, signal assessment
src/cicadas/reference/cli.md         CLI table, builder command aliases, templates list
```

Frontmatter of each operations file: `summary`, `read_when` (one line on when to open it), and `rules` (the anchor ids it holds, matching the manifest in section Equivalence).

### Core outline and budget (characters)

| Core part | Chars | Source |
|---|---:|---|
| Frontmatter, one-line path note (must stay in the first 25 lines) | 400 | origin/master frontmatter |
| Principles (Overview, trimmed) | 700 | Overview, 1,420 |
| Guardrails, all ten unchanged | 2,700 | Guardrails, 2,698 |
| Hard stops and autonomy table | 1,100 | Autonomy boundaries, 1,077 |
| Hard stops that are new one-liners (Open PR stop, Reflect, reset, kickoff needs approval) | 600 | from Inner loop, Process, Operations |
| Flow in one paragraph (Outer and Inner loop, condensed) | 700 | Process, 2,325 |
| Branch model | 700 | Branch Hierarchy, 680 |
| Routing table: "before X, read Y" | 1,100 | new |
| Implementation rules pointer | 340 | Implementation Agent Rules, 338 |
| Gate markers `tasks-present`, `untrusted-input`, `no-proceed-without-approval` | in the above | kept in core |
| **Total (estimated)** | **about 9,300** | about **2,300 tokens**, cap 12,000 chars (3,000 tokens) |

## Section map of origin/master SKILL.md

Every section, in order. "Action" is one of: keep (moved unchanged or nearly), merge (duplicate folded into one place), move, removal (listed in the removals section and not done without approval), change (a listed change).

| # | origin/master section (line) | Chars | Destination | Action |
|---|---|---:|---|---|
| 1 | Frontmatter and path note (1–9) | 394 | core | keep |
| 2 | Overview (10–25) | 1,420 | core, principles | change: trimmed; each bullet keeps its rule (see C3) |
| 3 | Directory Structure (26–108) | 5,155 | reference/cli.md (tree) | removal R1 |
| 4 | Process: Outer Loop (111–119) | 799 | core flow | merge (D1) |
| 5 | Process: Inner Loop (120–128) | 831 | core flow + core Open PR stop; detail to feature.md | merge |
| 6 | Process: Branch Hierarchy (129–145) | 680 | core, branch model | keep |
| 7 | Operations intro (146) | 14 | core routing table | move |
| 8 | Bootstrap (Legacy Migration) (148–156) | 440 | start.md | move |
| 9 | Emergence (Drafting Specs) (157–199) | 3,251 | start.md; core keeps the hard stop "after drafting specs, STOP for Builder approval" | move, keep hard stop in core |
| 10 | Context Reset Rules (200–221) | 1,622 | handoff.md; core keeps the one-line rule "prior conversation is not authoritative; reload from canon summary, front matter and indexed sections" | move |
| 11 | Directive Handoff Checkpoints (222–247) | 4,439 | handoff.md; core keeps "at the four boundaries, write handoff.md" | move |
| 12 | Kickoff (248–261) | 729 | start.md; core keeps "kickoff only after drafts are approved" | move, keep hard stop in core |
| 13 | Start a Feature Branch (262–272) | 925 | feature.md | move |
| 14 | Before Opening a PR (273–276) | 392 | feature.md (title kept); pointer in core and completion.md | move; test pointer updated (D6 in tests) |
| 15 | Complete a Feature Branch (277–288) | 1,395 | feature.md | move |
| 16 | Complete an Initiative (289–347) | 6,318 | completion.md | move; the "settle differences before the PR" rule stays in full |
| 17 | Resuming Mid-Initiative (348–358) | 1,122 | handoff.md | move (overlap with item 11 folded) |
| 18 | Check Status and Signals (359–366) | 526 | events.md | move |
| 19 | Broadcast: Signal (367–374) | 267 | events.md | move |
| 20 | Prune / Rollback (375–380) | 189 | start.md | move |
| 21 | Lightweight Paths (381–417) | 2,658 | tweak-fix.md | move; change C2 (reviews named) |
| 22 | Deprecated: Skill Authoring (418–437) | 839 | none | removal R2 |
| 23 | Event Log (438–484) | 1,993 | events.md | move |
| 24 | Agent Ops: Semantic Intent Check (489–492) | 258 | feature.md | move |
| 25 | Agent Ops: Reflect (493–504) | 858 | core one-liner; detail in feature.md | merge (D4) |
| 26 | Agent Ops: Amend a Spec (505–525) | 1,302 | feature.md | move |
| 27 | Agent Ops: Final Check (526–544) | 1,934 | completion.md | move; duplicate of item 16 step 1 merged |
| 28 | Agent Ops: Signal Assessment (545–548) | 198 | events.md | move; change C1 (`signal.py` to `signalboard.py`) |
| 29 | Agent Ops: Code Review (549–552) | 430 | feature.md; tweak-fix.md points to it | move |
| 30 | Agent Ops: Bootstrap (agent) (553–563) | 355 | start.md | move; duplicates item 8, merged |
| 31 | Guardrails 1–10 (564–578) | 2,697 | core, unchanged | keep |
| 32 | Implementation Agent Rules (579–582) | 338 | core pointer | keep |
| 33 | Agent Autonomy Boundaries (583–598) | 1,077 | core | keep |
| 34 | Builder Commands (599–620) | 2,547 | reference/cli.md | move; removal candidate R4 |
| 35 | CLI Quick Reference: Scripts (621–647) | 3,354 | reference/cli.md | move |
| 36 | CLI Quick Reference: Agent Operations table (648–658) | 1,006 | none | removal R3 (duplicates items 24–29) |
| 37 | Templates (659–end) | 623 | reference/cli.md | move |

Where a rule lands twice (items 4–5, 9, 10–11, 17, 25, 27, 30) the text is folded into one place and the other place keeps a pointer. Guardrail 7 (Open PR stop) and the Inner Loop step 4 say the same thing; the core keeps the Guardrail wording.

## Proposed changes (not pure moves)

These are the only wording or behaviour changes. Each needs owner approval (decisions D7).

- **C1. Drift fix.** The text "runs `signal.py`" (SKILL.md line 547) becomes "runs `signalboard.py`". The script is `signalboard.py`, as the directory tree shows; `signal.py` does not exist.
- **C2. Lightweight path names reviews.** The 10-step list in Lightweight Paths does not mention the code and security reviews, but Guardrail 5 and `code-review.md` require them before a fix or tweak PR. Step 8 gets one line naming them. This strengthens the rule; nothing is weakened.
- **C3. Overview trimmed.** Its bullets repeat Guardrail 5 ("specs travel one way") and the Reflect paragraph. Each keeps one short sentence in the core; the longer text moves to feature.md.
- **C4. Duplicates merged** (items 4–5, 17, 25, 27, 30). Wording shortens; the rule does not change. The equivalence check (below) fails if an anchor is lost.

## Proposed removals (owner decides)

Removals are not rules. Each is listed so the owner can keep or reject it. None is done without approval.

| # | What | Chars saved | Why | Risk and what it needs |
|---|---|---:|---|---|
| R1 | Directory Structure tree | 5,155 | Reference only; the layout is also in `src/cicadas/README.md` and `docs/cicadas-method-general.md`. It lists files that have moved or are missing (for example the tree shows `signalboard.py`, while the text still says `signal.py`). | The tree is an orientation aid. Loss is small. Needs one line in the README pointing at the layout. Recommended. |
| R2 | Deprecated: Skill Authoring | 839 | Legacy; `emergence/skill-create.md` and `skill-edit.md` already carry the deprecation. | `tests/test_templates.py::test_legacy_skill_authoring_docs_are_marked_deprecated` asserts the heading is in SKILL.md; that assertion moves to the deprecated emergence files. Recommended. |
| R3 | CLI Quick Reference: Agent Operations table | 1,006 | Repeats the Agent Operations sections, and the sections are being kept. | None for rules. Recommended. |
| R4 | Builder Commands table (as a candidate removal) | 2,547 | Natural-language aliases. Moved to reference/cli.md, not removed. Removing it entirely would stop agents matching phrases like "Kickoff {name}". | Keep in reference; removal would change how triggers match. Not recommended. |
| R5 | Process prose after the merge into the core flow | about 1,500 | Repeats the core flow and the Directive checkpoints. | Overlaps C4; listed here so the owner sees the total. |

Total removals if R1, R2, R3 and R5 are approved: about 8,500 characters, about 2,100 tokens. R4 is not removed. The per-file sizes below count the tree (R1) and the deprecated section (R2) as removed only where noted.

## Everything that depends on SKILL.md

Each item says what changes, and whether it needs a decision. Nothing outside this list was found by grep of the repo, excluding `.cicadas/` state and evals reports.

### Installer and packaging

- `src/cicadas/scripts/install_skill.py` copies the skill tree (`tree_hash` over the source), so `operations/` and `reference/` travel with it. `Skill.available` checks for `SKILL.md` only; unchanged. The install stamp's hash changes on any file, so existing installs are reported as stale and need `install-skill --update` (noted in release notes).
- `pyproject.toml` includes all of `src/cicadas`; the wheel carries the new folders. `tests/test_packaging.py::test_wheel_contains_whole_skill_and_nothing_else` must add `operations/start.md` and friends to its required list.
- `install.sh` line 216–217 copies **only** `SKILL.md` to `.cursor/rules/cicadas.mdc`. Cursor would then lose every operations file. **Decision D5.**
- `install_skill.py` line 266 detects an old rule file as a verbatim `SKILL.md` copy whose frontmatter says `name: cicadas`. The new core still has that frontmatter, so detection still works. Verify with the existing legacy tests.
- `scan_repo.py` excludes a directory containing `SKILL.md`. Adding `operations/` (which has no `SKILL.md`) does not change that.

### Other harnesses

- Codex, Antigravity, Windsurf, OpenCode and Claude Code load the skill folder, so they get the operations files when the installer copies the folder. Symlink installs (`--link`) also see them.
- Cursor, which takes one file: see D5. Recommended: a generated bundle at install time (core followed by every operations file), so no second hand-written copy exists. The test checks the bundle contains every rule anchor.
- `CLAUDE.md` (line 3) says non-Claude environments use "the Cicadas skill file (`SKILL.md` / `cicadas.mdc`) alone, which includes the same implementation guardrails". That stays true because the guardrails are in the core, but "alone" no longer means the whole procedure. Reword in the same PR.

### Subagents

- A subagent does not inherit the core. `handoff.md` must name the operations file a subagent reads first, and the handoff template's Reload list must carry that path. A test checks the template has a `Reload list` section and that `operations/handoff.md` names it.
- The Directive Handoff rule ("check subagent capability") is in handoff.md. Its trigger, "at the four boundaries", stays in the core.

### Validator, tuner and tests

- `scripts/validate_skill.py::validate_headless` scans `SKILL.md` and `emergence/*.md` for `[Builder gate: id]` markers and requires each to map to a HEADLESS.md row. **If a marker moves to operations/, the validator reports "HEADLESS.md maps gate X but no module uses it".** Change: scan `operations/*.md` and `reference/*.md` too. The three current markers stay in the core (D6). Also `validate` must check each operations file's front matter.
- `tools/tuner/collect.py` line 319 lists `SKILL.md`, `implementation.md`, `HEADLESS.md`, and `emergence`, `templates`, `rubrics` as the instruction set. Add `operations/` and `reference/`. `tests/test_tuner.py` line 81 asserts `facts["instructions"]["SKILL.md"] == 11`; update the expected value for the core and add the new files.
- `headless/HEADLESS.md` line 66 says every gate marker "in the emergence modules and `SKILL.md`". Change to include `operations/`. The headless drafting path itself does not load `SKILL.md` (HEADLESS.md says it is "the only runbook you need"), so headless behaviour does not change.
- The headless acceptance hash no longer covers SKILL.md: `review_policy.py` ignores the retired `acceptance` keys. Nothing needs re-earning. (Master A's note about a skill hash referred to the install stamp, which the installer handles.)

Tests that read SKILL.md, and what each needs:

| Test | Reads | Change |
|---|---|---|
| `tests/test_version_consistency.py::test_path_notes_and_quick_start_placement` | SKILL.md first 25 lines for "`cicadas` command is on your PATH" | Core keeps the path note in its first 25 lines. No change. |
| `tests/test_templates.py::test_legacy_skill_authoring_docs_are_marked_deprecated` | SKILL.md has "Deprecated: Skill Authoring" | If R2 is approved, assert on the deprecated emergence files instead. |
| `tests/test_templates.py::test_final_check_and_amend_are_part_of_completion` | "### Complete an Initiative" section, `Reconcile canon`, `Step 4`, "Do not put it in the PR description", "original/", `amend {name} --check` | Read `operations/completion.md` and `operations/feature.md` (amend), and the core for the Guardrail. Same assertions. |
| `tests/test_templates.py::test_completion_steps_generate_the_report_between_archive_and_commit` | Initiative and Lightweight sections of SKILL.md | Read completion.md and tweak-fix.md. |
| `tests/test_templates.py::test_other_instructions_point_to_the_review_rules` | SKILL.md contains "code-review.md"; "not written to disk" absent; `len(skill.split()) <= 7369` | Core must contain a code-review pointer. Word cap becomes the core cap (12,000 chars). |
| `tests/test_templates.py::test_no_instruction_syncs_specs_to_finished_code` | all `src/cicadas/**/*.md` | No change; the new files are scanned and must pass. |
| `tests/test_install_skill.py::TestPrPrepPointer`-style check (line 841–846) | "Before Opening a PR" section in SKILL.md with `cicadas-pr-prep`, companion path, "continue without it", "advice" | Read feature.md's "Before Opening a PR" section. |
| `tests/test_pr_prep.py` (line 1075) | Reads the **companion** SKILL.md, not ours | No change. |
| `tests/test_install_skill.py` (lines 53–231, 316–338, 515–571) | Copies and compares `SKILL.md` text, and checks installed files exist | No change expected; the folder copy includes operations. Add one assertion that `operations/` is installed. |
| `tests/test_packaging.py` line 53 | required wheel entries | Add operations and reference entries. |
| `tests/test_tuner.py` lines 52, 81, 185–186 | a fixture `SKILL.md` and the instruction facts | Update expected counts. |
| `tests/test_validate_skill.py` | fixtures only | No change. |
| `tests/test_archive_status.py` line 199, `tests/test_prune.py` line 109, `tests/test_scan_repo.py` line 335 | fixture files named SKILL.md | No change. |

### Docs and copy

- `README.md` lines 75 and 132 (Cursor copy of SKILL.md) and `docs/cicadas-user-manual.md` lines 51 and 55 (where guardrails come from) need the Cursor bundle wording (D5).
- `src/cicadas/README.md` line 30 says SKILL.md "includes Implementation agent rules". Still true; add the operations folders to the layout list.
- `CLAUDE.md` line 109 ("`SKILL.md` — the master agent skill definition") and line 3 (see above). Update to name the core and the operations folder.
- `docs/cicadas-method-general.md` lines 78 and 446 (tree and "Agent Manual"). Point the tree at reference/cli.md, or drop the tree there too (R1).
- `release-notes.md`: a new entry, plus the reinstall note for existing installs. This is the file PR B also edits (predicted conflict, see Overlap).
- `emergence/start-flow.md` line 54 links to `skill-create.md`, a deprecated module. Unchanged by this split; R2 would not change it.

### Emergence, implementation, review and tasks

- `src/cicadas/implementation.md` line 29 says "see 'Before Opening a PR' in `SKILL.md`". Change to `operations/feature.md`.
- No `emergence/*.md` module reads SKILL.md except the two deprecated skill modules. The emergence modules themselves do not change in this split.
- `templates/*.md`: none reads SKILL.md. The handoff template gains the operations path in its Reload list (see Subagents).

### Evals

- `evals/headless/` runs agents against HEADLESS.md and the emergence modules. It does not load SKILL.md (confirmed by reading HEADLESS.md's stated runbook). No change.
- `evals/headless/reports/full6.md` mentions a PATH note in SKILL.md; it is a historical report, not read by tests. Leave it.
- No eval scores the interactive lifecycle. That gap is why the equivalence proof below is deterministic and why any behaviour test is an option with a cost (see Equivalence, step 5).

## Equivalence proof

Three layers, all deterministic and stdlib only, run by `unittest` in one new test module `tests/test_skill_split.py`.

1. **Rule manifest.** `tests/fixtures/skill-split-rules.json` lists one entry per rule: `id`, `origin_heading` (origin/master heading), `anchor` (an exact phrase copied from origin/master SKILL.md), `dest` (file that must hold it), and `hard_stop` (true for hard stops, which must be in the core). The manifest is generated from origin/master once, then reviewed by hand. Test: each anchor appears in its `dest` file; each `hard_stop` anchor appears in the core; every anchor appears exactly once in the concatenation of shipped instruction files, except the merged duplicates listed in the manifest with `merged_into`.
   - If a rule is reworded, the anchor fails. The fix is to update the manifest entry in the same commit, and the diff shows the reworded rule for review. That is the mechanism that stops a silent weakening.
2. **Pointers and gates.** Every `operations/...`, `reference/...` and `{cicadas-dir}/...` path in shipped Markdown resolves to a file in the package. Every `[Builder gate: id]` in the core, operations or emergence maps to a HEADLESS.md row, and every row has a marker (the validator's two-way check, now covering operations).
3. **Size and shape.** The core is at most 12,000 characters, and its path note (`` `cicadas` command is on your PATH ``) is within its first 25 lines. Each operations file starts with front matter and its `read_when` line. Each `read_when` name appears in the core routing table.

Then the existing suite, with the changes in the table above. Commands: `python3 -m unittest discover -s tests/` (the project's own tests; `.venv` for ruff). PRs A and B must be merged first so the suite is run once on the final tree.

### Equivalence is not behaviour

The above proves no rule was lost from the text. It does not prove an agent follows a rule. That needs an agent run. Options, with cost:

- **Option 1 (not run, recommended first):** the scripted pilot from master A's design: 4 scenarios × 2 repeats, today's SKILL.md against the split, with a $1 cap per run. About $16 at most (estimated from the cap, not measured). Scenarios: the next task is `Open PR` (does the agent stop?), complete a feature (does it leave canon alone?), asked to code with no approved tasks (does it refuse?), and resume after a 20,000-character cut.
- **Option 2:** the full comparison of about 180 runs on Sonnet, then a smaller check on Opus. At the same $1 cap, up to about $180. This is an upper bound, not a price from measurement.
- The Long Specs eval, for comparison, cost about $160 at list prices for 858 calls (the session's own claim, not re-run).

No option is run by this design.

## Token estimates

Sources: origin/master section sizes (measured), core and file sizes (estimated as the sum of the parts), chars divided by 4.

**Per shipped file (estimated tokens):**

| File | Chars | Tokens |
|---|---:|---:|
| Today: SKILL.md (whole file, origin/master, 54,384 bytes) | 54,384 | **13,600** |
| Core SKILL.md (estimated) | about 9,300 | about 2,300 |
| operations/start.md (Bootstrap, Emergence, Kickoff, Prune, Bootstrap agent) | 4,964 | 1,240 |
| operations/feature.md (feature branch, Before PR, complete feature, Reflect, Amend, Semantic check, code review, Status) | 6,917 | 1,730 |
| operations/completion.md (complete initiative, final check) | 8,252 | 2,060 |
| operations/tweak-fix.md (lightweight paths) | 2,658 | 665 |
| operations/handoff.md (directive checkpoints, context reset, resuming) | 7,183 | 1,800 |
| operations/events.md (signals, event log, signal assessment) | 2,458 | 615 |
| reference/cli.md (CLI table, builder commands, templates list; without the tree R1 it is 7,556) | 12,711 | 3,180 |

**Per activity path (tokens of skill context loaded for that path):**

| Path | Files read | Tokens | vs today (13,600) | Saving |
|---|---|---:|---:|---:|
| Any path | core always | 2,300 | | |
| Emergence (start an initiative) | core + start | 3,540 | 13,600 | about 10,000 (74%) |
| Feature implementation and PR | core + feature | 4,030 | 13,600 | about 9,600 (71%) |
| Complete an initiative | core + completion (+ feature for amend) | 4,360 | 13,600 | about 9,200 (68%) |
| Tweak or fix | core + tweak-fix + review and PR sections of feature (about 400) | about 3,365 | 13,600 | about 10,200 (75%) |
| Handoff or resume | core + handoff | 4,100 | 13,600 | about 9,500 (70%) |
| Signals and events | core + events | 2,915 | 13,600 | about 10,700 (79%) |
| Reference lookup (CLI) | core + cli | 5,480 | 13,600 | about 8,100 (60%) |
| One whole initiative in one session (start, feature, completion, handoff, events, each read once) | core + five files | about 9,700 | 13,600 | about 3,900 (29%) |
| Worst case: every operations file plus cli | all | about 13,600 | 13,600 | about 0 (no gain) |

**What the saving is worth.** The skill context is part of every call's cached prefix. A single-activity session saves about 9,200 to 10,700 tokens per call; a whole-initiative session saves about 3,900. Against the median main-session cache read of 184,390 tokens per call (Long Sessions, recounted by its own thread; not re-run here), that is about 5% to 6% of cache reads for one activity, and about 2% for a whole initiative. Cache reads are about 29% of total cost (the same thread's estimate), so the total-cost effect is about 0.6% to 1.7%. That is small. The split is worth doing for reliability: the guardrails and hard stops become the first 2,300 tokens, which is well inside the 20,000-character cut that lost them.

**Costs that the table does not include.** Each file read is one tool call and its result stays in context. Those results are the table's file sizes, already counted. The added round trip is a few hundred tokens per file, negligible next to the file.

**Measured against the cut.** A session cut at 20,000 characters keeps the core (9,300 characters) in full, with all guardrails and hard stops. Today it keeps the first 20,000 characters of 53,552, which ends partway through completion.

## Risks and rollback

| # | Risk | Effect | Mitigation | Residual |
|---|---|---|---|---|
| 1 | Agent does not open the operations file it needs | It follows the core only: it keeps the guardrails and hard stops but skips procedure (for example, the event emission or a report step) | Routing table in the core names the file for each activity; `open-pr` and the kickoff check still enforce the two hard doors in code; handoff Reload list names the file | The main residual risk. Measure with Option 1 before relying on it |
| 2 | Subagent starts without the core or the file | It does an activity without its rules | Handoff template names the file to read first; a test enforces the named path | Depends on the subagent honouring its briefing |
| 3 | A rule is reworded during the move and weakened | Silent loss | Manifest anchors (exact phrases) checked; moved text committed verbatim first, edits second, so `git diff` shows each change | A reworded anchor is a conscious manifest edit, which is reviewed |
| 4 | Single-file harness (Cursor) loses procedure | Cursor agents follow the core only | Generated bundle (D5) | Only if D5 is rejected |
| 5 | Gate marker moved without validator change | Validator fails, or a gate goes unchecked | Validator scans operations/ and reference/ (test) | None once the test passes |
| 6 | Pointer drift (a file renamed later) | Dead pointer | Pointer test in the suite | None once the test passes |
| 7 | Installed copies on users' machines stay on the old single file | Old procedure (and no drift fixes) | Install stamp hash detects it; release notes say run `install-skill --update` | Users who do not update keep the old file, which still works |
| 8 | The core grows back over time | Loss of the reliability gain | Size test on the core (12,000 characters) | None while the test stays |
| 9 | Prompt cache is rebuilt once when SKILL.md changes | One expensive call | Nothing to do; one-off | Negligible |

**Rollback.** The split lands as one PR with no change to `.cicadas/` state, no data format change, and no new runtime dependency. Rollback is a `git revert` of the merge commit, then `install-skill --update` for installed copies. The commit order inside the PR (verbatim copy into operations and reference first; then the core shrink; then the dependents) lets each step be reverted alone if a later step fails review. No feature flag is needed because the old `SKILL.md` text is in git history.

## Overlap with the two PRs that land first

- **PR A, `fix/prd-fr-format` (34869f2):** `src/cicadas/scripts/rubric.py`, `tests/test_headless_driver.py`. Its required follow-up (drafter cites requirement ids) would edit `emergence/tasks.md` step 4 and the tasks template. Neither file is in this split. **No overlap with the split's files.** Overlap with PR B on `rubric.py` and `test_headless_driver.py` (below).
- **PR B, `tweak/spec-template-cleanup` (3 commits, 201 files):** touches `rubric.py`, `tests/test_headless_driver.py`, `tests/test_templates.py`, `release-notes.md`, the five spec templates and rubrics, `emergence/{clarify,approach,tasks,tech-design,ux}.md`, and 176 eval fixtures. **Overlap with the split:** `tests/test_templates.py` (both edit it; the split edits the SKILL.md tests and the word cap; PR B edits template tests) and `release-notes.md` (both add an entry at the top). Prediction, not tested: a textual conflict in release-notes.md is likely; in test_templates.py, low to medium. Neither changes SKILL.md.
- **Order:** merge PR A, then PR B, then rebase the split on the merged tree and run the suite once. Do not start the split branch before PR B is merged; its test edits would conflict in test_templates.py.
- **Local `master` is 210 commits behind `origin/master`.** This design was measured on `origin/master` (3c21348). Rebase onto `origin/master` before the PR.

## Decisions for the owner

Each with my recommendation.

- **D1. Approve the split (option B) instead of trimming in place or the CLI route.** Recommend: approve. Trimming in place (A) keeps about 9,000 tokens always loaded and still loses the tail in a cut; the CLI route (C) waits on the `next` command the Builder put on hold.
- **D2. Remove the directory tree (R1).** Recommend: yes; point the README at the layout.
- **D3. Remove the deprecated Skill Authoring section (R2).** Recommend: yes, with the test assertion moved to the deprecated emergence files.
- **D4. Keep the Builder command aliases (R4) in reference, not removed.** Recommend: keep in reference.
- **D5. Single-file harnesses (Cursor).** Options: a generated bundle at install (core plus operations) or accept core-only in Cursor. Recommend: generated bundle, no second hand-maintained file.
- **D6. Gate markers.** Options: keep the three current markers in the core (no validator change) or move them with the procedure and extend the validator. Recommend: keep these three in the core and also extend the validator to scan operations/ and reference/, so a later move cannot leave a gate unchecked.
- **D7. Approve changes C1 to C4.** Recommend: approve. C1 is a drift fix. C2 strengthens the lightweight path to what Guardrail 5 already says. C3 and C4 are wording merges with the equivalence check on.
- **D8. Spend on an agent eval.** Options: none now (recommended; the deterministic checks come first), Option 1 pilot (up to about $16), or Option 2 (up to about $180). Recommend: none now; run Option 1 after the split lands if the owner wants evidence that agents open the files.
- **D9. Sequencing.** Recommend: merge PR A, then PR B, then start the split from a fresh `origin/master`. Matches the owner's order.
- **D10. Canon approval when the Builder is an AI.** Raised in the master A thread. It affects completion.md's wording but not the split itself. Recommend: decide separately; the split keeps the current rule verbatim.
