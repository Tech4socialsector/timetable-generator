# Course list import and faculty availability

How a term's courses get in, and how the Programme Office then marks when each faculty member is busy.

## The process
1. **Import courses** from the Course list (*Import*, top right) or from *Bulk upload*. Both use the same upload
   (`course_plan.preview` → `course_plan.import_upload`): new rows are added, filled cells update existing rows,
   empty cells keep what is stored, nothing is deleted, and rows with problems are skipped and listed.
2. **Faculty are added automatically.** Every faculty email on a course that isn't in the term yet becomes a
   `TT Faculty` with every teaching-day slot **free** and *Availability checked* **off**
   (`tt_section.create_missing_faculty`). Name and evening flag come from the campus Faculty Master when the
   person is there.
3. **Mark busy slots.** The import result says how many faculty still have every slot free and links to
   *Faculty availability*. That page shows a notice with the count, an **Availability** column
   (*To check* / *Checked*) and a filter. Opening a person shows the weekly grid: click a slot to toggle
   **Free / Busy**, or a day or slot name for the whole column or row.
4. *Availability checked* ticks itself when anyone changes a day, or adds a faculty member by hand or from a full
   workbook. Tick it by hand for someone who really is free in every slot. A later import never resets it.

## Sample template
`course_plan.download_template(plan)` (GET, needs read access to the term), from the Import dialog and the
*Course_Plan template* button on Bulk upload. Sheets:

| Sheet | Contents |
|---|---|
| Course_Plan | Headers only, the exact columns the upload reads. |
| Categories | Headers only. |
| How to fill | Each column: what to enter, with an example. |
| Course_Plan example | One filled row. Programme, school, cohort and faculty come from the campus's Master Data when it has some. |
| Categories example | One filled row (left out when the term already has categories). |

The upload reads only Course_Plan and Categories, so uploading the template unchanged adds nothing.

## Who can do what
- **Import:** create or write permission on `TT Section` (the button is hidden otherwise; the server checks too).
  Refused while the term is frozen, finalised, or generating. The school rule still applies per row.
- **Mark busy slots:** write permission on `TT Faculty` (System Manager and Timetable Manager by default; school
  PO roles where Settings → Roles allows it, for faculty in their school). Maker-checker applies when the term
  has *Changes need verification* on.

## Data
- `TT Faculty.availability_checked` (Check). Patch `v1_0.faculty_availability_checked` ticks it for existing
  faculty, except those added automatically from a course whose teaching days are all still free.
- `import_upload` also returns `faculty_added` (emails) and `faculty_to_check` (faculty on the term's courses
  not yet checked).

## Tests
- Unit: `timetable_app/tests/test_course_plan_upload.py` (template, faculty added free and unchecked,
  checking by slot change or by hand, viewer refused).
- End to end: `frontend/e2e/course-import.spec.js`, run with `yarn test:e2e` in `frontend/` against a running
  site (`E2E_BASE_URL`, and `E2E_USER`/`E2E_PASSWORD` or `E2E_SID`). It creates and deletes its own campus and term.
