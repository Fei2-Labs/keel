# Guardrails

- Keep `memory/raw/` immutable.
- Do not promote volatile session details into durable memory.
- Prefer patching and append-only logs over silent overwrite.
