# Subagent SOP

A subagent is a child runtime with its own context window. Use one when:
- The work involves heavy reading (>3 files / >100 lines / a webpage).
- The work has many independent units (process N meeting transcripts in parallel).
- The output must be verified by an independent agent.

## File-IO protocol
Working dir: `temp/<task_name>/`.

Files:
- `input.txt` — initial prompt. Long inputs go in companion files referenced by absolute path.
- `output.txt`, `output1.txt`, ... — appended by the subagent. `[ROUND END]` marks the end of a turn.
- `reply.txt` — main agent writes this to give the subagent its next instruction.
- `_stop` — main agent writes this to terminate the subagent at the next turn boundary.
- `_keyinfo` — main agent writes this to inject info into the subagent's working memory.
- `_intervene` — main agent writes this to add a one-shot instruction to the next turn.

## Spawn
```bash
python -m core.runtime --task <task_name> --input "..." --bg
# or, for long inputs:
echo "long input" > temp/<task_name>/input.txt
python -m core.runtime --task <task_name> --bg
```

`--bg` prints PID and returns. Without `--bg`, the call blocks.

## Watching the subagent
Don't sleep-poll blindly. Instead:
1. Read `output.txt` after a short delay.
2. If direction looks wrong, write `_intervene`.
3. If you have what you need, write `_stop` to save turns.

For verification subagents, also pass `verify_context.json` (task description, plan path,
deliverables, required checks). The subagent reads this on first turn.

## Map mode (parallel)
For N independent units (e.g. process N meeting files):
1. Main agent dumps each unit to its own input file.
2. Spawn N subagents, each pointed at its own file.
3. Wait for all `[ROUND END]`s, then aggregate.
Constraint: don't run two subagents that need the same exclusive resource (browser tab, single
shared file).

## Anti-patterns
- Running every task as a subagent. Only delegate when the main context is the bottleneck.
- Writing detailed steps in `input.txt`. The subagent is just as smart — give it the goal, not the
  steps.
