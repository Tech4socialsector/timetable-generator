# Campuses and terms

A **campus** (`TT Campus`) owns its Master Data (schools, programmes, cohorts, rooms, faculty, time slots)
and its **terms** (`TT Plan`, one per timetable cycle).

## Screens
- **Campuses** (`/timetable`): one card per campus with its term count and latest term. *New campus* shows
  for people with create permission on `TT Campus`.
- **Campus** (`/timetable/campuses/<campus>`): the campus's terms and Master Data counts.

## New term dialog
Opened from *New term* on the Campus page.

| Field | Notes |
|---|---|
| Campus | Only when the dialog is opened without a campus. Required. |
| Term name | Required. Suggested as `<campus> <cycle name>` until the user types their own. |
| Cycle name | Optional, e.g. *January 2027*. |
| Starts on / Ends on | Optional dates, side by side (stacked on phones). *Ends on* cannot be before *Starts on* (checked in the dialog and in `TT Plan.validate`). |
| Start from | Only when the campus already has terms: an empty term, or a copy of one. |

Errors show under the field (no browser tooltips). Server errors show at the bottom of the form.

## Delete a campus
- **Who:** anyone with **delete** permission on `TT Campus` (shipped for System Manager and Timetable
  Manager; change it in Settings → Roles). `get_summary(campus)` returns `can_delete_campus`, which shows
  the *Delete campus* button on the Campus page.
- **Endpoint:** `timetable_app.api.master_data.delete_campus(campus)`, POST only. It checks read access to the
  campus and delete permission on it, then deletes its Master Data (cohorts, faculty, programmes, schools,
  rooms, slots, in that order), then the campus. Each record is deleted with normal permission checks.
- **Refused when:**
  - the campus has terms, including terms the user can't see. Delete or move them first.
  - people are limited to the campus by a User Permission. Removing it would give them every campus, so
    their access is changed by hand in Settings → Roles first.
- **Confirmation:** the user types the campus name. The dialog says how many Master Data records will go.
  It cannot be undone.
- **Tests:** `timetable_app/tests/test_master_data.py` (`test_delete_campus_*`).
