
# Instruction Module: Bug Fix (Clarify Bug)

Clarify a bug with the Builder and write a concise `buglet.md` in `.cicadas/drafts/{name}/`, from the template. Follow this process exactly; do not skip steps unless instructed. The start questions and the rest of the path are in `{cicadas-dir}/operations/tweak-fix.md`.

1. **Understand**: ask for observed behavior and reproduction steps if unclear. [Builder gate: bug-repro]
2. **Analyze**: scan the codebase for the likely cause. No deep refactor or redesign.
3. **Draft**: keep it punchy, with actionable reproduction steps, a simple direct fix, and automated test coverage.
4. **Review**: present `buglet.md` to the Builder for approval.

If the fix needs architectural changes, a database migration, a new dependency or more than 2 to 3 modules, **inform the Builder** and suggest the full `Clarify` (initiative) path. [Builder gate: escalate-to-initiative]

---
_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
