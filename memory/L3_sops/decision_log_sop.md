# SOP — Decision log (ADR-lite)

## When to log a decision (the test)
Would a teammate joining in 6 months wonder "why did we go with X over Y?" If yes, log it.
Day-to-day operational choices ("which Slack channel to use") don't count.

## Steps
1. Title the decision in 5–8 words. Use a stable verb form: "Use Postgres for primary store",
   "Defer mobile until Q3".
2. Status: `Proposed | Accepted | Superseded | Rejected`.
3. Context: the constraints and forces in play. 2–4 sentences.
4. Decision: the one-sentence verdict.
5. Consequences: what this commits us to / closes off. 2–4 bullets.
6. Owner: a person, not a team.
7. `log_decision` — appends to `projects/<slug>/decisions.md`.

## Superseding
If a new decision overrides an old one:
1. Patch the old entry's Status to `Superseded` and add `Superseded by: <new title>`.
2. Log the new decision with `Status: Accepted` and a `Supersedes: <old title>` line in Context.

## Anti-patterns
- Decisions in meeting notes only. Always also `log_decision`.
- Anonymous owners. "The team" is not an owner.
- Future-tense vagueness. "We may consider X" is Proposed at most.
