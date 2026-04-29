# SOP — Stakeholder update

## Trigger
User says "draft an update for <name/role>" or "send a sponsor email".

## Steps
1. Read `projects/<slug>/stakeholders.md` — confirm the recipient's *interest level* and
   *information style* (high-detail / exec summary / decision-only).
2. Pull the latest `status_report`. If older than 3 days, regenerate it first.
3. Draft an email with:
   - One-sentence headline ("On track" / "At risk: X" / "Blocked").
   - 3 bullet TL;DR.
   - The asks (if any) — explicit, in bold.
4. `ask_user` for review before treating as final. Never claim to have sent.

## Anti-patterns
- Burying the headline. The recipient should know status from the first line.
- Asking for things in passing. "Need budget approval" buried in paragraph 3 = no approval.
- Sending the same content to everyone. Sponsor wants different detail than tech lead.
