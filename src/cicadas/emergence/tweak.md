
# Instruction Module: Tweak

Define a small improvement with the Builder and write a concise `tweaklet.md` in `.cicadas/drafts/{name}/`, from the template. Follow this process exactly; do not skip steps unless instructed. The start questions and the rest of the path are in `{cicadas-dir}/operations/tweak-fix.md`.

1. **Define intent**: clarify the specific improvement. [Builder gate: tweak-intake]
2. **Scope check**: under 100 lines, no new dependencies.
3. **Draft**: state the intent, list the code or UI changes, and include automated tests.
4. **Review**: present `tweaklet.md` to the Builder for approval.

If it grows in scope or complexity, or needs an architecture change, a database migration or a new dependency, **inform the Builder** and suggest the full `Clarify` (initiative) path. [Builder gate: escalate-to-initiative]

---
_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
