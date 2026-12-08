# Trial cycle checklist

Run one full timetable cycle on a **staging site** (never the live site) before the app is used for real.
Each step says what to do and what you should see. Tick the box when it matches; when it doesn't, write
what happened in the **Notes** column at the end of the section, with a screenshot.

Time needed: about one working day, plus solver time.

## 0. Before you start

**Site**
- [ ] A staging site with a copy of the app at the release you want to check (`bench --site <staging> migrate`,
      `bench build --app timetable_app`, restart done).
- [ ] You can open `https://<staging>/timetable` and sign in.

**Files**
- [ ] Master Data workbook for one campus (Schools, Programmes, Cohorts, Classrooms, Faculty, Slots).
- [ ] The real Course_Plan and Categories workbook for one cycle (for example the January 2027 one).
- [ ] A second, smaller Course_Plan file for one school only (5–10 courses), to test adding to the cycle.

**People** — create these staff users in **Settings → Roles & Permissions → New Staff User**, each with
the campus set. Use test email addresses you can read.

| Who | Roles | Campus |
|---|---|---|
| Programme Office lead | Timetable Manager | (all campuses) |
| Approver | Timetable Approver | (all campuses) |
| SOE PO | SOE_PO_RW | your campus |
| SOE PC | SOE_PC_RW | your campus |
| SOD PC | SOD_PC_RW | your campus |
| SOE viewer | SOE_PO_RO | your campus |
| Other-campus user | SOE_PC_RW | a different campus |

- [ ] In **Settings → Roles & Permissions**, the `_RW` school roles have **Read, Write and Create** on
      Section, Faculty, Meeting and Category.

Notes:

## 1. Look and settings (Programme Office lead)

- [ ] The top bar is blue with an amber line under it; the side menu is white; the app name and logo show.
- [ ] **Settings → Appearance**: change the main colour, then **Reset to APU defaults**. The app follows each change.
- [ ] The menu has no "not built yet" pages: every item opens a working screen.
- [ ] **Collapse menu** at the bottom shrinks the menu to icons and back.

Notes:

## 2. Master Data (Programme Office lead)

1. Open **Master Data**, choose or add the campus.
2. Upload the Master Data workbook.
   - [ ] The preview lists each sheet with new / changed / unchanged rows and any problems.
   - [ ] After import, Schools, Programmes, Cohorts, Classrooms, Faculty and Slots show the right counts.
3. Upload the same file again.
   - [ ] Everything shows as unchanged; nothing is duplicated.
4. Change one room's capacity in the file and upload.
   - [ ] Only that room shows as changed.

Notes:

## 3. Create the term (Programme Office lead)

1. **Campuses** → open the campus → **New term**: name and term dates. Do not copy another term.
   - [ ] The top bar then shows **Timetabling / campus / term**; clicking the campus goes back to its terms.
   - [ ] The dialog says time slots come from the campus's Master Data.
   - [ ] Screens say **Term** (not Plan) and **Sub-term** for the parts of a term.
2. Open **Term setup**.
   - [ ] The time slots match the Slots in Master Data ("Time slots match … Master Data").
   - [ ] Campus is a drop-down, not free text.
3. Set teaching days and regular days; add the sub-terms (Sub-term ID, start, end). Save.
   - [ ] Saved without errors.

Notes:

## 4. Upload Course_Plan and Categories (each school's PO)

1. Sign in as **SOE PO**. Open **Bulk upload** (the **Add Course_Plan & Categories** tab).
2. Choose the full Course_Plan + Categories file.
   - [ ] Other sheets are listed as ignored.
   - [ ] Rows of other schools show "School … is not yours" and will be skipped.
   - [ ] The upload checks list category and Master Data problems (unknown rooms, capacity above the room, a
         category used by two schools, …).
3. **Add to this cycle**.
   - [ ] Only SOE courses are added; the skipped rows are listed.
   - [ ] Programmes, rooms and faculty names were filled from Master Data.
4. Sign in as **Programme Office lead** and upload the full file (to add all schools).
   - [ ] New courses are added; SOE courses already there show as unchanged.
5. Upload the small one-school file with one changed value (for example seats) and one empty cell.
   - [ ] The changed value is updated; the empty cell keeps the stored value; no course is deleted.
6. **Course list**
   - [ ] Course ID, Sec, Course title and Category are always first and can't be hidden.
   - [ ] Faculty, Theory, Lab and Seats show by default; **Columns** lists the rest A–Z.
   - [ ] The number of sections matches the file.

Notes:

## 5. Faculty, rooms, meetings, categories (PC and PO)

1. As **SOE PC**, open **Faculty availability**.
   - [ ] Only faculty named in the Course Plan are listed; a note says how many others are hidden.
   - [ ] An SOE faculty member opens for editing; set their availability and save.
   - [ ] A faculty member who only teaches for another school opens read-only.
2. **Classrooms & labs**: block one room on one day. Save.
3. **Meetings**: add a programme meeting slot for an SOE programme.
4. **Course categories** (as **SOE PO**): change Scheduling_Type / Scheduling_Count of an SOE category.
   - [ ] Saved.

Notes:

## 6. Access limits

| Check | Sign in as | Expected |
|---|---|---|
| [ ] Edit an SOD course | SOE PC | Opens read-only; saving through Desk shows "You can only change records of your own school" |
| [ ] View all schools | SOE PC | All schools' courses are visible |
| [ ] Edit anything | SOE viewer (`_RO`) | Strip says roles are read-only; nothing can be saved |
| [ ] See this term | Other-campus user | The campus and its terms do not appear under Campuses; the term's link gives "no permission" |
| [ ] Upload another school's rows | SOE PO | Those rows are skipped |

Notes:

## 7. Verification (maker-checker)

1. As **Programme Office lead**, open **Changes to verify** and turn on **Changes need verification**.
2. As **SOE PO**, change an SOE course's title.
   - [ ] **Changes to verify** shows it as Pending, with before → after; the menu shows a count.
   - [ ] On **Course list** the course has an amber **Pending** tag, and the note above the list links to Changes to verify.
   - [ ] SOE PO can't verify their own change; another PO can't either.
3. As **SOE PC**, click **Verified**.
   - [ ] It moves to Verified with the PC's name.
4. As **SOE PC**, change a faculty member's availability; as **SOE PO**, **Reject** it with a reason.
   - [ ] The availability goes back to what it was.
5. As **SOE PO**, change only Scheduling_Type of an SOE category.
   - [ ] No pending change is created (POs don't need verification for this).
6. Add a course and delete another as **SOE PO**; reject both as **SOE PC**.
   - [ ] The added course is removed; the deleted course is back.

Notes:

## 8. Rules and generation (Programme Office lead)

1. **Rules & preferences**: switch off one preference (for example Preferred room layout); change one weight. Save.
   - [ ] The switched-off row shows **Off** and its slider is locked.
2. **Check & generate → Check readiness**.
   - [ ] Problems are listed; pending changes (if any) show as a warning.
3. Fix blocking errors, then **Generate** with a realistic time limit (20–30 minutes for the full term) and
   **Start from** the imported workbook timetable or the last good version — from scratch a full term may
   find nothing ([why](../generate/full-term-walkthrough.md#why-generation-was-slow)).
   - [ ] Progress updates live while it runs (stage and best result so far).
   - [ ] Write down: time taken ______, hard issues ______, preference misses ______.
4. Open the new version.
   - [ ] The switched-off preference does not appear among preference misses.

Notes:

## 9. Review and checks

1. Open the new version from **Versions & review**: view by cohort, faculty, room and programme.
   - [ ] The menu has one **Versions & review** item, and it stays highlighted while a version is open.
   - [ ] Sessions show in the right days and slots; clashes are red; non-regular slots are striped.
2. Drag a session to another slot.
   - [ ] If it clashes you're asked first; after moving, the hand icon shows on it.
3. **Timetable checks**
   - [ ] Heatmap counts look right; clicking a red cell lists only that slot's issues.
   - [ ] **Sessions not placed** is empty for a generated version.
4. **What-if**: try moving two sessions, **Check**.
   - [ ] Before / after counts and new / resolved clashes show; nothing is saved until **Apply**.
5. **Free slots**: choose a cohort, then a faculty member, then a room from the lists.
   - [ ] Each shows its week with Free / Busy per slot and the number of free slots.
6. **What-if → Absence or closure**: a faculty member away for one day; then a room closed for the whole week.
   - [ ] The classes hit are listed, with clash-free slots (faculty) or free suitable rooms (room); nothing is saved.

Notes:

## 10. Approval and publishing

1. As **Programme Office lead**, **Submit for approval** on the version.
2. As **Approver**, **Request changes** with a comment, then (after a fix and resubmit) **Approve**.
   - [ ] The term shows as finalised; data pages become read-only.
3. **Reports & exports**: download the **Complete workbook** and **Download input workbook**.
   - [ ] Both open in Excel; the input file uses Course_Plan, Course_ID, Course_Title, Scheduling_Type and
         Scheduling_Count.

Notes:

## 11. After publishing

1. **Term calendar**: add a holiday on a teaching day and a room booking on a slot where a class is.
   - [ ] Teaching days drop by one on that weekday; the booking shows the clashing class.
   - [ ] Contact hours per course look right for one course you check by hand.
2. **My timetable**: as a faculty member who is in the term (their email or linked user), open the page.
   - [ ] It opens on their own timetable; **Add to calendar (.ics)** imports into Google/Outlook with the holiday left out.
3. **Change requests**: as **SOE PC**, request to move one class with a reason.
   - [ ] The request shows clashes, if any.
   - [ ] As **Programme Office lead**, **Check & apply**: the class moves in the published timetable.
   - [ ] Request a second move and **Reject** it with a reason.
4. **Activity & messages**
   - [ ] The changes, verifications, version events and requests from this trial are listed with who and when.

Notes:

## 12. Freeze

1. As **Programme Office lead**, on **Changes to verify**, **Freeze cycle** (all changes must be verified first).
   - [ ] Every page shows "This cycle is frozen"; editing and uploads are blocked.
2. **Unfreeze**.
   - [ ] Editing works again.

Notes:

## 13. Sign-off

| Item | Result |
|---|---|
| Sections failed | |
| Solver time on the full term | |
| Hard issues left after review | |
| Open questions for APU | |
| Ready for production? (yes / no, why) | |

Tested by: ____________  Date: ____________  Release / commit: ____________
