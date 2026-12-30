---
summary: "Handoffs and resuming: the procedure, moved verbatim from SKILL.md."
read_when: "Read at a directive checkpoint, after a context reset, when resuming mid-initiative, or as a subagent starting from a handoff."
---

### Context Reset Rules

Context resets are workflow boundaries, not magic memory deletion. A skill cannot guarantee that a host agent forgets prior conversation state, so Cicadas defines what to trust and reload next.

**Branch Reset**:
1. At branch start, if the host supports it, ask for context clearing, compaction, or a fresh session/subagent.
2. Regardless of host support, treat prior detailed conversation as non-authoritative.
3. Reload only `canon/summary.md`, the front matter of the active specs, and the indexed sections needed for the current branch or partition.
4. Open full documents only if compact artifacts leave ambiguity, conflict, or missing acceptance criteria.

**Phase Reset**:
1. After Builder approval of Clarify, UX, Tech, Approach, or Tasks, refresh the approved document's front matter.
2. If the host supports it, ask it to clear or compact detailed drafting history before starting the next phase.
3. Start the next phase from approved summaries and the indexed sections explicitly required by that phase.
4. Treat older drafting dialogue as background only; the approved files are authoritative.

**Partition Reset**:
1. When starting a new partition, if the host supports it, prefer a fresh or compacted context.
2. Default to partition-scoped loading: `canon/summary.md`, `approach.md` front matter + current partition section, and `tasks.md` front matter + current partition tasks.
3. Treat other partitions as out of scope unless compatibility, sequencing, or ambiguity requires expansion.
4. Escalate to broader spec loading only when the compact partition context is insufficient.

### Directive Handoff Checkpoints

The Reset rules above are conditional ("if the host supports it, ask…") because a skill cannot force a host to clear or compact. But at four specific workflow boundaries the work that follows is **execution-driven** — structured, derivable from approved artifacts, and not dependent on continuous Builder dialogue — so Cicadas treats the reset as a **directive checkpoint** rather than an optional ask. (Note: an agent has no tool to self-trigger a host-level `/clear`/`/compact`; the only fully agent-controlled equivalent is delegating to a fresh subagent with an isolated context.)

**The four execution-driven boundaries**:

| Boundary | Why it's execution-driven |
|---|---|
| After drafting & approving Approach + Tasks | Structured/derivable once PRD/UX/Tech are approved — no Builder sparring required to execute it |
| After Kickoff | Mechanical, script-driven; light context either way |
| After each partition (feature branch) completion | Natural isolation boundary already (separate `feat/` branch / optional worktree) |
| After Initiative completion | Canon synthesis is heavy lifting a subagent can absorb; final commit/review stays with the Builder per the Agent Autonomy Boundaries table |

> **PRD/UX/Tech-design is intentionally excluded.** That phase is the Builder-sparring loop the Emergence Hard Stop Rule protects (one spec at a time, approval between each). Adding a directive checkpoint there would either interrupt the dialogue with reset prompts or hand drafting to a subagent and flatten the sparring into one-shot generation. It keeps the conditional **Phase Reset** guidance above, untouched.

**At each of the four boundaries, the agent MUST**:
1. Refresh front matter on the affected specs per the relevant Reset rule above (Phase/Partition Reset steps for front matter refresh still apply).
2. Write a `handoff.md` (see template below) capturing what just completed and what comes next.
3. **Check subagent capability** (once per session — cache the result, do not re-probe at every checkpoint): inspect your available tool set for `Agent`/`Task` directly. This is a runtime check, not an assumption — listing the tool in `allowed-tools` does not guarantee the host has actually granted it for this session (permissions are project- and session-scoped and can be denied at runtime).
   - **If present** → delegate the next chunk of work to a fresh subagent, passing the `handoff.md` contents as its self-contained briefing, so the orchestrator's own context stays flat across the boundary (no human pause required — enables long autonomous runs). Before accepting the subagent's output, run the **Code Review** operation (`{cicadas-dir}/emergence/code-review.md`: by separate reviewers) as a gate: evaluate the subagent's draft/diff/synthesis against the relevant specs (task completeness, conformance, security/correctness/quality scan, tiered Blocking/Advisory findings) and surface results before proceeding or handing back to the Builder. This compensates for the lost continuous human dialogue during delegated execution.
   - **If absent** → before falling back, surface a one-time callout to the Builder: *"Subagent delegation (`Agent`/`Task`) isn't available in this session, so Cicadas will use the more token-expensive single-thread + `/clear` pattern for the rest of this initiative. To enable the cheaper path, add `Agent`/`Task` to this project's tool permissions and start a fresh session."* Then write the handoff, explicitly recommend the Builder run `/clear` (or the host's equivalent reset), state the exact reload list from the handoff, then resume from it per the Resume rule below.

**`handoff.md` template** (`{cicadas-dir}/templates/handoff.md`): a compact, agent-authored artifact with front matter (`boundary`: one of `approach-tasks | kickoff | partition-complete | initiative-complete`, `initiative`) and sections **Just completed**, **Approved/authoritative state** (pointers to files + headings, not prose copies), **Next action**, **Reload list**, and **Carry forward** (open decisions, deviations, signals to recheck).

**Storage convention**: `.cicadas/active/{initiative}/handoff.md` for in-initiative boundaries (`approach-tasks`, `partition-complete`); `.cicadas/handoff.md` for boundaries that span initiative lifecycles (`kickoff`, `initiative-complete`), since `active/{name}/` may not yet exist (pre-kickoff) or may already be archived (post-completion).

### Resuming Mid-Initiative

If picking up a session already in progress (new conversation, resumed context):

1. **Resume from handoff first**: check for `.cicadas/active/{initiative}/handoff.md` and `.cicadas/handoff.md`. If either exists, read it as the authoritative pointer to current state, consume its **Reload list** before opening anything else, then delete or archive the file so it can't linger as stale state someone trusts later. This applies whether the resume is a Builder picking the conversation back up after `/clear` or a freshly spawned subagent starting from the handoff as its prompt.
2. Run `python {cicadas-dir}/scripts/cicadas.py status` to get current state.
3. Read `.cicadas/active/{initiative}/tasks.md` to find the first unchecked task.
4. Check for any unread signals in the status output.
5. Verify you are on the correct registered branch (`git branch --show-current` and cross-check against `registry.json`) before proceeding.
6. If no handoff was present, apply the relevant reset rule before continuing: Branch Reset for a branch resume, or Phase Reset if resuming a spec-writing step.
