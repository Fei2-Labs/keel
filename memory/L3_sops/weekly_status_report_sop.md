# SOP — Weekly status report

## Trigger
User says "status report / weekly update / send the Friday email" or scheduler fires
`scheduled/examples/morning_briefing.json`-style task.

## Steps
1. Identify the project. If unspecified, list active projects with `search_memory` and `ask_user`.
2. `status_report project=<slug>` → produces `projects/<slug>/deliverables/status_YYYYMMDD.md`.
3. `file_read` the previous status report (last in `deliverables/`). Diff against this week's:
   - What moved (DONE delta)
   - What slipped (still OPEN with same Due date)
   - New risks since last report
4. Patch the new report with a "What changed" section at the top — three bullets max.
5. `ask_user`: "Ready to send? Channel?" — never auto-send external messages.

## Anti-patterns
- Don't pad. Three bullets per section beats ten.
- Don't claim a task is done because it's marked DONE in `tasks.md`. Spot-check at least one open
  task to make sure the status reflects reality.
- Don't reformat the existing template — the consistent shape is the value.
