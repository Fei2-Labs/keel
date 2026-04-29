# Scheduled task SOP

The runtime supports two modes of recurrence:

1. **Polling scheduler** — drop a JSON spec in `scheduled/`. A scheduler (run via
   `python -m core.runtime --reflect scheduled/scheduler.py`) wakes every 60 s, decides whether
   a task should fire, and enqueues it.
2. **Reflect mode** — a single Python script with `check()` and optional `on_done(result)`. The
   runtime calls `check()` every `INTERVAL` seconds. If it returns a non-None string, that string
   is enqueued as a task. Useful for "watch this folder", "watch this RSS", "ping me when X".

## JSON spec format
```json
{
  "schedule": "08:00",
  "repeat": "daily",
  "enabled": true,
  "prompt": "Generate the morning briefing for active projects.",
  "max_delay_hours": 6
}
```

`repeat`: `daily | weekday | weekly | monthly | once | every_Nh | every_Nd`.
`max_delay_hours`: don't fire if we missed by more than this (machine off, etc.).

## On-trigger protocol
First action when a scheduled task fires: `update_working_checkpoint` with the destination report
path (the scheduler injects this in the prompt). This guarantees you don't lose where to write the
output mid-task.

Reports go to `scheduled/done/YYYY-MM-DD_<task>.md`. The scheduler uses the file's mtime to gate
the next firing — don't manually rename/delete done reports.

## Reflect example
See `scheduled/examples/morning_briefing.json` for the JSON form, and write a `.py` reflect script
when the trigger needs computation more complex than a clock check.
