# karpathy-harness

A greenfield LLM harness that combines:

- a minimal GenericAgent-style execution loop,
- a Karpathy-style auditable memory/wiki system,
- and layered steering and project persistence inspired by PM second-brain workflows.

## Repository layout

- `agents/` role steering files
- `.trellis/` Trellis workflow, tasks, workspace journals, and spec guidance
- `core/` runtime, loop, handler, memory, and tool registry
- `steering/` global system prompt, constitution, policies, and tool schema
- `tools/` local tool implementations
- `memory/` layered memory plus wiki/raw/schema storage
- `projects/` per-project templates and workspaces
- `evals/` smoke, regression, and benchmark checks
- `scripts/` bootstrap, indexing, and validation helpers
- `scheduled/` scheduled task definitions
- `temp/` ephemeral run artifacts

## Core ideas

### Runtime kernel
The runtime uses a compact loop with explicit tool dispatch and turn-by-turn continuation prompts. Tools return structured step outcomes so the loop can continue, stop, or hand off to the user.

### Memory model
This repo uses two persistence modes:

1. **Operational memory** for checkpoints and episodic session logs.
2. **Knowledge memory** for immutable raw sources, wiki pages, and governed schema/policy files.

### Steering model
The control plane is file-based and layered:

1. `steering/CONSTITUTION.md`
2. `steering/SYSTEM.md`
3. `steering/AGENTS.md`
4. `agents/*.md`
5. `.trellis/workflow.md` + `.trellis/spec/*` (when present)

### Memory boundary

This repository intentionally keeps both memory systems:

1. `.trellis/workspace/` and `.trellis/tasks/` are the primary workflow memory for active development sessions.
2. `memory/` remains the durable harness-native knowledge base (wiki/raw/schema/episodes).

Rule of thumb:
- Use Trellis files for task lifecycle and session continuity.
- Use `memory/` for long-lived, project-level knowledge that should outlast task archives.

## Current status

This scaffold includes the initial runtime kernel, memory layer, steering files, project templates, and smoke tests. It is designed to be extended with additional tools, role prompts, schedulers, and provider backends without changing the core loop shape.

## Next development targets

- add richer tool coverage
- add wiki ingestion and lint flows
- add optional subagent reflection/scheduling workflows
- add provider integrations and broader eval coverage
