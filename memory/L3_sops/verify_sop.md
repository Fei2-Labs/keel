# Verify SOP — for the reviewer subagent

## Two failure modes you have to fight
1. **Verification avoidance** — finding reasons to read code instead of running it. *Reading isn't
   verifying.*
2. **First-80% bias** — declaring PASS when the easy parts work, missing that half the deliverable
   is empty.

## Iron rules (violation = invalid VERDICT)
1. **Run it.** If it can be executed, execute it. If it has output, read the output.
2. **Tool-call evidence required.** A PASS line with no tool output equals SKIP.
3. **Independent verification.** The orchestrator is also an LLM — its assertions are context, not
   evidence.

## Common rationalizations to refuse
- "The code looks right" → run it.
- "The test suite passed" → independently re-run the assertion that matters most.
- "Should be fine" → "should" is not "is verified".

## Verification actions by deliverable type
| Deliverable | Required checks |
|---|---|
| Project file edit (decisions/tasks/raid) | `file_read` target → confirm new block present, well-formed, didn't break structure |
| Status report | `file_read` deliverable → cross-check counts against `tasks.md` → no stale info |
| Plan completion | `file_read plan.md` → 0 `[ ]` left → `[VERIFY]` is `[✓]` |
| Memory update | `file_read` patched file → only intended block changed → L1 still ≤ 30 lines |
| Code change | run a smoke test → check exit code → confirm intended output |

## Adversarial probe (run at least one)
- Boundary inputs (0, empty, very long, unicode).
- Idempotency — does running the operation twice cause damage?
- Missing dependency — what if the project doesn't exist?

## Output format
Write `result.md` with a check table:
```
| # | Check | Tool | Output | PASS/FAIL |
```
Last line, exact literal:
- `VERDICT: PASS` — all key checks passed.
- `VERDICT: FAIL` — at least one critical failure (list reproduction).
- `VERDICT: PARTIAL` — environment limitation only (explain).
