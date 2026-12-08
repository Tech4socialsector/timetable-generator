# Generate a timetable for one programme

**Screen:** Check & generate → *2. Generate a timetable* → **Programme**.

By default a run schedules every section of the term. Choosing a programme limits the run to the
sections that programme takes part in (sections whose *Programmes* column lists it — shared courses
such as `MAEDU, UG, MAECCE` count for each programme they list).

## Two ways to run it

| Other programmes | What the solver does | Result | Can be submitted? |
|---|---|---|---|
| **Leave out (this programme only)** | Schedules only the programme's sections. Other programmes are ignored, so shared faculty and rooms are not checked against them. | A draft of that programme only. | No — it is not a full term timetable. |
| **Keep from *version*** | Schedules every section, but holds each session of the other programmes at its day, slot and room in the chosen version (hard constraint). Only the chosen programme moves. | A complete timetable: the kept programmes plus the new one, clash-checked together. | Yes. |

Notes for *Keep from*:
- The kept version must be a completed version of the same term.
- A kept session whose slot is no longer allowed (data changed since that version) or that has no
  entry in the kept version is scheduled freely; the run log lists them.
- If the kept timetable already has clashes among the other programmes, the run cannot satisfy the
  hard rules and ends as *Failed* with "No timetable can satisfy all hard constraints…".
  Fix those clashes (or keep from a clash-free version) first.

## Where it shows
- **Versions** list: under the name, "`MADEV` only" or "`MADEV` re-generated".
- **Review**: the header line says the same; *Submit for approval* is hidden for a programme-only draft.
- `TT Version` fields: `programme` (Data) and `keep_from` (Link → TT Version), both read only.

## API
- `timetable_app.api.scheduler.list_programmes(plan)` (GET) — the term's programmes with their section count.
- `timetable_app.api.scheduler.generate(plan, …, programme=None, keep_from=None)` (POST) — `keep_from`
  needs `programme`; the programme must be in the term and have at least one section.
- `timetable_app.api.review.submit_version` refuses a version with `programme` and no `keep_from`.

## Related fix
A run that found no timetable (e.g. infeasible) used to end with a database error
("Column 'objective' cannot be null") instead of the readable reason. It now stores 0 for the
objective and bound and shows the reason.
