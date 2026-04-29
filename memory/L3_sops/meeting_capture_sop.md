# SOP — Meeting capture

## Trigger
User pastes a transcript / meeting notes, or says "capture this meeting".

## Steps
1. Identify project (from input, or `ask_user` with active projects as candidates).
2. Distill into four buckets — read the input twice before writing anything:
   - **Notes** — crisp restatement, ≤ 15 bullets.
   - **Decisions** — only sentences with a verb of commitment. Each gets an owner.
   - **Action items** — `- [ ] @owner — what — by when`. Default `by when` to one week if not stated.
   - **Open questions** — what wasn't resolved.
3. `log_meeting` with the four sections.
4. For each action item, `update_tasks op=add` with status=OPEN, owner=@... .
5. For each decision, `log_decision` (status=Accepted unless explicitly tentative).

## Style guardrails
- Don't paraphrase claims that aren't in the input. Mark `(unspecified)`.
- Don't promote a vague intent to a decision. "Consider X" stays in Notes; "We will do X" goes to
  Decisions.
- Don't auto-attribute. If the speaker isn't named, owner is `(unassigned)`.

## Done check
`file_read` the new meeting file → confirm all four sections present and the action items are
single-line, checkable.
