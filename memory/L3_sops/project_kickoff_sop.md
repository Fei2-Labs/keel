# SOP — Project kickoff

## Trigger
User says "new project / start a project / kick off X".

## Steps
1. **Slug it.** If the user gave a name, normalize to `lowercase-kebab`. If no name, propose 1–2
   based on the one-liner and `ask_user`.
2. **`new_project`** with slug, title, one-liner.
3. **Fill `brief.md`** — `file_patch` the placeholders. Required sections (already in template):
   *Why now*, *Definition of done*, *Stakeholders*, *Constraints*, *Out of scope*. If the user only
   gave a one-liner, draft each section as a question and `ask_user` once.
4. **Seed `tasks.md`** — translate the brief's "definition of done" into 4–8 atomic tasks. Use
   `update_tasks op=add` per task; don't write the file by hand.
5. **Risks pass** — propose 2–3 likely risks based on the brief; ask user to confirm; `raid_review
   op=add` the confirmed ones.
6. **First decision** — log the kickoff decision itself: who's accountable, the agreed scope, the
   deadline. `log_decision` with status=Accepted.
7. **Cadence** — ask user for status cadence (default: weekly Friday). Log to L2 facts under
   `[Calendars / cadences]`.

## Anti-patterns
- Don't auto-fill stakeholders from training-data priors. Ask.
- Don't open more than 8 tasks on day one — backlog ≠ plan.
- Don't skip the kickoff decision: it's what later "Superseded" decisions will reference.

## Done check
`status_report` for the new project — verify it renders cleanly with non-zero open tasks.
