# Keel Self-Evolution Model

A concrete design for making Keel progressively better at its job through
structured feedback loops. Every mechanism maps to existing Keel primitives
(memory layers, episodes, SOPs, skills, roles) so implementation is incremental.

---

## Core Principle

**Observe → Reflect → Distill → Govern.**

Every session produces observable signals. Periodic reflection extracts
patterns. Distillation promotes patterns into durable knowledge. Governance
prevents drift and corruption. The cycle repeats.

```
  ┌──────────────────────────────────────────────────────────┐
  │                    SESSION (per-task)                     │
  │                                                          │
  │  User request → Agent loop → Tool calls → Outcome        │
  │       │                                       │          │
  │       ▼                                       ▼          │
  │  Working memory                         Episode log      │
  │  (key_info, context)                    (outcome, tags,  │
  │                                          turns, errors)  │
  └──────────────────────┬───────────────────────────────────┘
                         │
              ┌──────────▼──────────┐
              │  REFLECT (per-task) │
              │                     │
              │  Self-critique      │
              │  Failure tagging    │
              │  Success scoring    │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │  DISTILL (periodic) │
              │                     │
              │  Pattern clustering │
              │  SOP generation     │
              │  Skill proposals    │
              │  Prompt patches     │
              │  Fact updates       │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │  GOVERN (always)    │
              │                     │
              │  Verification gate  │
              │  Authority policy   │
              │  Rollback log       │
              │  Human approval     │
              └─────────────────────┘
```

---

## What Evolves

| Substrate | Where it lives | Current state | Evolution target |
|-----------|---------------|---------------|-----------------|
| **Facts** | `memory/L2_facts/` | Manual distillation | Auto-proposed from verified tool output |
| **SOPs** | `memory/L3_sops/` | Manual from retros | Auto-generated from failure clusters |
| **Skills** | `skills/` | User-created | Agent-proposed from novel successful patterns |
| **Steering prompts** | `steering/`, `agents/` | Static | Patch proposals from eval-driven analysis |
| **Episode quality** | `episodes/sessions.jsonl` | Flat log, no scoring | Scored with outcome + importance |
| **Memory retrieval** | `search_memory()` | Keyword frequency | Utility-weighted ranking |

---

## The Six Mechanisms

### 1. Rich Episode Logging

**What changes:** Episodes gain structured outcome signals instead of just a text summary.

**Current state:** `append_episode(summary, kind, project, tags)` — a flat text blob.

**New episode schema:**

```python
{
    "ts": "2026-04-30T09:00:00",
    "kind": "session",
    "project": "alpha-launch",
    "tags": ["planning", "artifact"],
    "summary": "Generated Q2 status report",
    "outcome": "success",          # success | partial | failure | abandoned
    "turns": 4,                    # agent loop turns used
    "tools_used": ["status_report", "file_read"],
    "errors": [],                  # tool errors encountered
    "reflection": "...",           # self-critique (mechanism #2)
    "importance": 6                # 1-10, scored by mechanism #3
}
```

**Why:** Every downstream mechanism needs this signal. Without structured
outcomes, the agent can't distinguish what worked from what didn't.

**Implementation:** Extend `append_episode` in `memory.py`. The `run_forever`
loop in `runtime.py` already has access to the handler (which tracks tool
calls and errors) — pipe that data through.

---

### 2. Per-Task Self-Reflection

**What changes:** After each task, the agent generates a brief self-critique
before the episode is logged.

**Trigger:** End of every agent loop run (in `run_forever`, after the gen loop).

**Reflection prompt (injected as a final turn):**

```
Rate this task outcome 1-10 for importance (would a future session benefit
from knowing this?). Note: what went well, what was inefficient, and what
you'd do differently. One paragraph max.
```

**What gets stored:** The reflection text and importance score go into the
episode record. This is cheap — one extra LLM call with minimal context.

**Governance:** Reflections are ephemeral by default (episode layer only).
They only get promoted to durable memory through mechanism #4.

**Inspiration:** Reflexion (Shinn et al.) — the key insight is that
self-generated verbal feedback is often more useful than scalar rewards
for LLM agents.

---

### 3. Importance-Triggered Memory Consolidation

**What changes:** When accumulated episode importance crosses a threshold,
a consolidation pass runs automatically.

**Trigger:** Sum of `importance` scores since last consolidation > 50
(roughly 8-12 sessions of meaningful work).

**Consolidation process:**

1. Read recent episodes since last consolidation
2. Cluster by project and topic (tag overlap + keyword similarity)
3. For each cluster, generate a consolidated reflection:
   - What patterns emerged?
   - What facts were verified repeatedly?
   - What failures recurred?
4. Route outputs through the existing `start_long_term_update` distillation
   gate (L2 facts, L3 SOPs, wiki pages)

**Governance:** Uses the existing memory management SOP and three-criteria
gate (action-verified, non-volatile, non-obvious). The consolidation is
*proposed*, not auto-committed — the distillation pass decides what qualifies.

**Inspiration:** Generative Agents (Stanford) — importance scoring +
threshold-triggered reflection. Adapted from their importance > 150 trigger.

---

### 4. Failure-Driven SOP Generation

**What changes:** Recurring failures automatically trigger SOP proposals.

**Trigger:** 3+ episodes with `outcome: failure` sharing the same error
pattern or tool within a rolling 14-day window.

**Process:**

1. Cluster failure episodes by error signature (tool name + error type)
2. For each cluster with 3+ occurrences:
   a. Synthesize the root cause from the episode reflections
   b. Draft a new SOP or patch to an existing one
   c. Present to user via `ask_user` before committing
3. If approved, write to `memory/L3_sops/` and add L1 pointer

**Example:** If `generate_gantt` fails 3 times due to missing date fields
in tasks, the system proposes an SOP: "Before generating a Gantt chart,
verify all tasks have start/end dates. If missing, prompt the user."

**Governance:** Always human-approved. SOPs are append-only (new file or
patch, never overwrite). The existing retro SOP already does this manually —
this automates the trigger.

**Inspiration:** Azure SRE agents — automated incident → postmortem → runbook
generation. Reflexion — failure memory that prevents repeat mistakes.

---

### 5. Skill Auto-Proposal from Novel Successes

**What changes:** When the agent successfully handles a novel task type
(no matching SOP or skill), it proposes a new skill.

**Trigger:** A successful task where:
- No existing skill was activated
- No SOP was referenced
- The task took 5+ tool calls (non-trivial)
- The user didn't correct the approach

**Process:**

1. After task completion, check if the pattern is novel
2. Extract the workflow: what tools were called, in what order, with what
   logic
3. Draft a `SKILL.md` capturing the pattern
4. Present to user: "I handled [X] successfully. Want me to save this as
   a reusable skill?"
5. If approved, save via `create_skill`

**Example:** User asks to "compare two projects' RAID logs side by side."
Agent reads both, generates a comparison table. Proposes a `raid-comparison`
skill with the template and workflow.

**Governance:** Always user-approved. Skills are isolated (own directory),
easy to delete. The existing skill-creator skill provides the template.

**Inspiration:** Voyager — the Minecraft agent that writes, verifies, and
stores skills in a retrievable library. LATM (Large Language Models as
Tool Makers) — agents that create reusable tools from one-off solutions.

---

### 6. Utility-Weighted Memory Retrieval

**What changes:** Memory search results are ranked by utility, not just
keyword frequency.

**Current state:** `search_memory` counts keyword occurrences and sorts
by count. A file mentioned 10 times ranks above a critical SOP mentioned
once.

**New ranking signal:**

```
score = keyword_hits * 1.0
      + recency_bonus          # files accessed in last 7 days: +2
      + access_frequency_bonus # from file_access_stats.json: +log(count)
      + episode_utility        # avg importance of episodes referencing this file
```

**Implementation:** `search_memory` already has access to `ACCESS_STATS`.
Add episode cross-referencing: when an episode mentions a file path, that
file's utility score gets a bump proportional to the episode's importance
and outcome (success = +1, failure = -0.5).

**Governance:** Ranking changes are transparent (scores returned in search
results). No data is modified — this only changes retrieval order.

**Inspiration:** MemRL — Q-value weighted memory retrieval where memories
that led to successful outcomes are retrieved preferentially.

---

## Evolution Cadences

| Cadence | What happens | Trigger |
|---------|-------------|---------|
| **Per-turn** | Working memory checkpoint | Every tool call (existing) |
| **Per-task** | Reflection + episode logging | End of agent loop (new) |
| **On-failure** | Failure tagged in episode | Tool error or user correction (new) |
| **On-threshold** | Memory consolidation | Importance sum > 50 (new) |
| **On-pattern** | SOP proposal | 3+ similar failures in 14 days (new) |
| **On-novelty** | Skill proposal | Successful novel multi-step task (new) |
| **Periodic** | Wiki health check | Weekly scheduled task (new) |

---

## Governance Model

Every mutation to durable state passes through gates:

```
Episode log (append-only, no gate)
        │
        ▼
Reflection (auto-generated, stored in episode, no gate)
        │
        ▼
Consolidation proposal ──► Distillation gate (3-criteria check)
        │                         │
        │                    FAIL: discard
        ▼
    L2/L3/Wiki draft ──► Authority policy check
        │                         │
        │                    FAIL: discard
        ▼
    Human approval (for SOPs and skills)
        │
        ▼
    Commit + append to wiki/log.md
```

**Rollback:** Every durable write is logged in `wiki/log.md` (append-only)
with a timestamp and source. If a bad SOP or fact is committed, the log
provides an audit trail. Files can be patched or archived — never silently
deleted.

**Safety rails:**
- `memory/raw/` remains immutable (Constitution rule #2)
- Episode logs are append-only (never edited)
- SOPs and skills require human approval before commit
- Facts go through the existing 3-criteria distillation gate
- No mechanism can modify `steering/CONSTITUTION.md` or `steering/SYSTEM.md`

---

## Implementation Roadmap

### Phase 1: Observability (foundation)
1. **Rich episode logging** — extend `append_episode` with outcome, turns,
   tools_used, errors fields
2. **Per-task reflection** — add reflection prompt at end of agent loop
3. **Importance scoring** — include in reflection output

*Estimated effort: ~100 lines across `memory.py` and `runtime.py`*

### Phase 2: Automated Feedback Loops
4. **Failure-driven SOP generation** — scheduled scan of failure episodes
5. **Importance-triggered consolidation** — threshold check after each episode

*Estimated effort: ~150 lines, new `tools/evolution.py` module*

### Phase 3: Creative Self-Improvement
6. **Skill auto-proposal** — post-task novelty detection
7. **Utility-weighted retrieval** — enhanced `search_memory` ranking

*Estimated effort: ~100 lines across `memory.py` and `skills.py`*

### Phase 4: Advanced (future)
8. **Cross-project knowledge transfer** — promote project-local insights to
   global L2/wiki when they appear in 2+ projects
9. **Eval-driven prompt optimization** — mine failure episodes, generate
   steering prompt variants, evaluate against held-out episodes
10. **Role performance tracking** — per-role success rates to inform model
    tier routing (connects to the model routing feature)

---

## What This Does NOT Do

- **No self-modifying code.** The agent never edits its own Python source.
  It evolves knowledge (facts, SOPs, skills), not implementation.
- **No unsupervised prompt mutation.** Steering prompts (`SYSTEM.md`,
  `CONSTITUTION.md`) are never auto-modified. Prompt improvements are
  proposed as patches for human review.
- **No unbounded growth.** Consolidation compresses episodes. SOPs are
  capped at practical length. Skills are individually deletable.
- **No silent degradation.** Every evolution is logged. Bad evolutions
  are traceable and reversible.
