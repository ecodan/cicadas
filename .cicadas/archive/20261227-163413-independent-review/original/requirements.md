# Requirements: independent-review

Source: `.cicadas/review-findings.md` (19-26 December), finding 1 and suggested initiative 1. Chosen by the Builder.

## Finding

> **Separate reviewers catch things; self-review mostly does not.**
> Evidence: code review stopped work 2 times in 12, security 1 in 8, the final check 5 in 11, spec review 8 in 17.
> The stops in code, security and the final check came from separate reviewers; six self-reviews stopped nothing.

## Request

> Use a separate agent for code and security review whenever one is available.

## Raised by the Builder during Clarify

The brief must answer:

- What model is picked to run the review agent.
- Whether the review agent has access to the original requirements, so that it can understand the code.
- The review model is set up during Cicadas init, and checked at every kickoff in case it is not set.
- The review model is user-level config (`~/.cicadas/config.json`); a project may override it.
- The reviewer model is chosen by launching a second agent with it: through `cicadas review` first, with a built-in subagent as the fallback.
- Two reviewers, one for code review and one for security review.
- Interactive spec review is not included.
- `open-pr` gets no new warning about self-review.
- Review findings are never checked in (`review.md` or any copy of them).
- The CLI runs code review and security review on any Cicadas-compatible codebase.
- A partition cleans up the findings files already committed. Git history is left as it is.
- `open-pr` is blocked by a security review `block`, as by a code review `block`.

Decided after the spec review:

- Exception: the final check's results stay committed, because `open-pr` and PR descriptions need them.
- Exception: `consistency-findings.md` stays committed and hashed. It records contradictions between specs, not flaws in code, and headless approval depends on it. It stays visible in a public repository, including any design risk it mentions.
- Feedback that a headless run is still revising against is input, not findings. It may be committed while the run is active. Archived feedback is not committed.
- The separate-reviewer instructions are delivered first.
