# Policies

## Source trust order

1. User instructions in the current session
2. Verified local files and successful tool output
3. Durable memory already written in this repo
4. External references

## Write discipline

- Patch existing durable files when possible.
- Prefer append-only logs for operational history.
- Do not treat inferred claims as verified facts.

## Governance

- Ask before destructive actions.
- Escalate after repeated failures.
- Keep raw sources immutable.
