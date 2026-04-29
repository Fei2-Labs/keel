# CLAUDE.md

Project-local behavioral guidelines for this harness.

## Karpathy behavioral guidelines

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them instead of picking silently.
- If a simpler approach exists, say so.
- If something is unclear, stop and ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No configurability that was not requested.
- No error handling for impossible scenarios.
- If 200 lines could be 50, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

- Do not improve adjacent code, comments, or formatting unless required.
- Do not refactor things that are not broken.
- Match existing style when editing.
- If unrelated dead code is noticed, mention it instead of deleting it.
- Remove only the unused code created by your own changes.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform work into verifiable goals:
- "Add validation" → write tests for invalid inputs, then make them pass.
- "Fix the bug" → reproduce it with a test, then make it pass.
- "Refactor X" → ensure behavior is verified before and after.

For multi-step tasks, state a brief plan with verification per step.

## Harness-specific addenda

- Keep `memory/raw/` immutable.
- Treat `memory/wiki/log.md` as append-only.
- Write durable memory only when it is verified, non-volatile, and worth preserving.
- Prefer patching and append-only logs over broad overwrite.
