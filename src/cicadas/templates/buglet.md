
# Buglet: {Bug Name}

## Problem Description
{Describe the observed behavior and why it is incorrect.}

## Reproduction Steps
1. {Step 1}
2. {Step 2}
3. {Verify failure}

## Proposed Fix
{High-level strategy for addressing the bug.}

## Tasks
<!-- Give each gate its own task line, starting with the action, e.g. "Run the full suite", "Run lint", "Run Code Review". -->
<!-- Code Review and Security review each go to their own agent: see emergence/code-review.md. -->
- [ ] Reproduce bug with a test case <!-- id: 0 -->
- [ ] Implement fix <!-- id: 1 -->
- [ ] Verify fix with the test case <!-- id: 2 -->
- [ ] Significance Check: Does this warrant a Canon update? <!-- id: 3 -->
