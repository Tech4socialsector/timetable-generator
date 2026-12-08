# Generate a full term from a workbook — walkthrough and timings

A run-through of one full term, from the workbook to a clash-free timetable, using the APU file
`Combined_UG_PG_Jan27_10102026_C_with_timetable.xlsx` (413 sections, 796 sessions, 285 faculty,
105 rooms, 8 sub-terms). The numbers come from a run on a development site on 2026-12-01
(16 cores, 8 solver threads).

## Steps

| # | Where | What to do | Result with this file |
|---|---|---|---|
| 1 | **Campuses** → Bangalore → **New term** | Name the term and give its dates (here 18 Jan – 8 May 2027). | Term created. |
| 2 | **Bulk upload** → **Replace with a full workbook** | Choose the .xlsx. Tick **Also import the existing timetable (796 sessions) as a version**. | Preview 0.3 s, import 2 s: 7 programmes, 8 sub-terms, 58 categories, 105 rooms, 285 faculty, 9 meeting rows, 413 sections, and the version *Imported from workbook*. |
| 3 | **Check & generate** → **Run check** | Fix every blocking problem; read the warnings. | 1 blocking error — see [Data fix](#data-fix-needed-in-the-file). 20 warnings (cohort load, few slot options, no Master Data). |
| 4 | **Course list** | Fix the blocking row, then **Run check** again. | *Ready to generate*. |
| 5 | **Rules & preferences** | Keep *Prevent double booking across overlapping terms* on. Leave weights at 100 unless the team agreed otherwise. | — |
| 6 | **Check & generate** → **Generate** | Version name, **Time limit 20–30 min**, **Start from: Imported from workbook**. | First complete timetable after 46 s; after 20 min: **0 hard issues**, 132 preference misses. |
| 7 | **Versions & review** | Open the version; look by cohort, faculty and room; use **Timetable checks**. | 0 clashes, 0 sessions not placed. |
| 8 | Review → **Submit for approval**; approver → **Approve** | Approval freezes the term. | — |
| 9 | **Reports & exports** | Download the complete workbook. | — |

### Data fix needed in the file

`category_multi_school`: category **crx** is used by 40 rows with school *SoDev, SCS, SOE, UG* and by
one row with school *SOE* only — row **91_PG**, course **668818** *SOE open course Aesthetic and Art in
Education – Visual Art – Collage Making*. Give that row the same school list as the other crx rows (or
its own category), in the file or in **Course list**.

## Why generation was slow

Measured on the same term with the solver's own log:

| Run | Presolve | First timetable | After the time limit |
|---|---|---|---|
| Before (from scratch) | **~11 min** (two single-threaded *probing* passes: 286 s + 355 s) | none in 15 min | nothing saved; the earlier 30-min run on this data also found none |
| Probing off (sub-terms grouped), from scratch | 12 s | none in 15 min | — |
| Probing off, cross-term rule off, from scratch | 43 s | none in 10 min | — |
| UG only, probing off | 6 s | 147 s | feasible, but cohort clashes |
| **Whole term, probing off, Start from workbook** | **14 s** | **46 s** | **0 hard issues** |

1. **Presolve probing (fixed in the app).** CP-SAT's presolve *probing* step ran single-threaded for over
   ten minutes on this model (147k variables, 2,255 no-overlap constraints holding 321k intervals) before
   the search even started. The app now turns probing off (`cp_model_probing_level = 0`). Presolve takes
   ~14 s; the small Demo term also solves faster (28.5 s → 11.6 s, same optimum).
2. **From scratch the problem is very hard.** UG alone (591 sessions) needs ~2.5 min for a first timetable;
   with the PG programmes on top no timetable is found in 15 minutes. The engine treats cohort clashes as
   a heavy penalty (1,000,000 each, `src/solver.py` `_add_hard_wall`), so early timetables carry hundreds
   of cohort clashes that the search then has to remove.
3. **Start from a good timetable.** The workbook's own timetable has no cohort clashes (its 122 issues are
   116 cross-term room double bookings, 3 faculty and 3 room-size issues). Starting from it (**Start from**)
   the solver repairs those and has a complete clash-free timetable within a minute.
4. **A run always uses its whole time limit** unless it proves the timetable optimal, which a term this
   size never does. The penalty kept falling: 11.6 M at 46 s, 7.4 M at 5 min, 1.37 M at 17 min. A longer
   limit buys fewer preference misses, not correctness.

### What to do

- Full terms: generate with **Start from** set to the imported workbook timetable or the last good
  version. Each new version becomes the next run's starting point.
- No earlier timetable: generate the largest programme alone first (Programme = UG, see
  [one programme](generate-one-programme.md)), then the whole term starting from that draft.
- Read the run log (**Versions** → version → log): it now contains a `[solver log]` part with the
  presolve time, slow presolve steps, when search started and each better timetable found.

### Possible next improvement (not done)

The cross-term rule adds one no-overlap per *pair* of overlapping sub-terms, per room and per faculty
member (25 pairs here). Grouping sub-terms that run on the same days into one no-overlap each (3 groups
here) enforces the same rule with half the size (1,001 constraints / 161k intervals). With probing off,
neither the grouped version nor a run without the cross-term rule found a timetable from scratch in
10–15 minutes, so this is not the bottleneck and was not changed.
