# choresapp — ideas & friction log

Running list of things that could come after v1. Not commitments — just
parking spots so they aren't lost.

## Likely next

- **Inline edit.** v1 has no edit (mirrors pantry's lean v1) — to change a
  task you delete + re-add. Add an edit affordance (HTMX inline form swap).
- **Per-person assignment (opt-in).** v1 is a deliberately shared list. If the
  house wants ownership later: an optional `assignee` field + a small editable
  member list + a "my tasks" filter. Keep "unassigned/shared" the default so
  the simple case stays simple.
- **Calendar-anchored recurrence.** v1 computes the next due date from the
  completion date (good for "every ~N days"). Add a per-chore option to anchor
  to a fixed schedule instead (e.g. rent on the 1st) using the original due
  date as the base — the `_next_due` helper already isolates this.

## Maybe

- **Snooze / postpone** a due date by a tap (e.g. +1 day, +1 week).
- **Sort/group toggle** — group the active list by area, or sort by priority
  vs. due date.
- **Done retention policy.** v1 shows the newest 50 done tasks; older ones are
  hidden but still in the DB. Add a periodic purge (or a "clear done" button)
  if the table grows.
- **Quick-add presets** for common recurring chores.
- **Counts on the hub tile** (e.g. "3 overdue") — would need the hub to read a
  small JSON endpoint rather than just ping for reachability.

## Friction log

- (none yet — add observations here as the app gets daily use)
