# SOP — RAID review (Risks · Assumptions · Issues · Dependencies)

## Cadence
- Every weekly status (light review).
- Before each major milestone (full review).
- Whenever a meeting surfaces a slip signal.

## Definitions (kept tight to avoid bucket-shopping)
| Type | Definition | Example |
|---|---|---|
| Risk | Something that *might* go wrong, with non-trivial probability. | Vendor delivery slipping. |
| Assumption | Something we're treating as true that hasn't been verified. | "Engineering has 3 weeks of free capacity." |
| Issue | Something that already went wrong. | Spec ambiguity surfaced in QA. |
| Dependency | Work elsewhere that we are blocked on. | Legal review of MSA. |

## Steps
1. `raid_review op=show` for current state.
2. Walk through each entry. For each:
   - Still relevant? If no, mark `Status=CLOSED` (don't delete).
   - Severity changed? Update.
   - Mitigation up to date? Update.
3. Add new entries with `op=add`. Severity = L/M/H. Each one needs an owner; `(unassigned)` is a
   bug, not a fact.

## Anti-patterns
- Calling everything a Risk. Issues are real and should be in their own bucket — they get fixed,
  not mitigated.
- Letting CLOSED entries pile up. Once a quarter, archive closed entries (move to a section at
  the bottom) but never delete.
