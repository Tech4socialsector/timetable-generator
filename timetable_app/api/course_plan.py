"""Course_Plan and Categories upload for a timetable cycle (APU functional workflow, Part 1).

Several Programme Offices upload during a cycle, so an upload adds to the cycle's data and never deletes:
  * Course_Plan rows are matched on Course_ID + section number, Categories on their ID.
  * New rows are added. For rows that already exist, a filled cell replaces the stored value and an empty cell
    keeps it, so each school's upload only touches what it sends.
  * Every row is saved on its own; a row with a problem is skipped and reported, the rest still go in.
  * Other sheets in the workbook are ignored. Programmes, rooms and faculty details come from the campus's
    Master Data instead (see fill_from_master).
The school rule (school_scope.py) still applies to each row, so a school's PO can upload only their school's courses.
"""

from __future__ import annotations

from collections import Counter

import frappe
from frappe import _

from timetable_app.api.common import check_plan, plan_rows
from timetable_app.api.data_io import _file_bytes, category_values, section_values
from timetable_app.api.master_checks import validate_rows
from timetable_app.engine.scenario_builder import col, section_key, split_list
from timetable_app.engine.workbook import file_sheet_name, read_workbook
from timetable_app.school_scope import school_access
from timetable_app.timetable_generator.utils import DAY_FIELDS

SHEETS = ("Categories", "Sections")  # internal names; "Sections" is the Course_Plan sheet
SECTION_FIELDS = list(section_values({}))
CATEGORY_FIELDS = list(category_values({}))


# --------------------------------------------------------------------------- checks


def _check_upload(plan: str):
	check_plan(plan)
	if not (frappe.has_permission("TT Section", "create") or frappe.has_permission("TT Section", "write")):
		frappe.throw(_("You do not have permission to upload courses."), frappe.PermissionError)
	if frappe.db.get_value("TT Plan", plan, "frozen"):
		frappe.throw(_("This cycle is frozen. Unfreeze it before uploading data."))
	if frappe.db.get_value("TT Plan", plan, "status") == "Finalised":
		frappe.throw(_("This semester plan is finalised. Reopen it before uploading data."))
	if frappe.db.exists("TT Version", {"plan": plan, "run_status": ("in", ["Queued", "Running"])}):
		frappe.throw(_("A timetable is being generated for this semester plan. Wait for it to finish or cancel it."))


def _read(file_url: str) -> tuple[dict[str, list[dict]], list[str]]:
	rows = read_workbook(_file_bytes(file_url))
	if "Sections" not in rows and "Categories" not in rows:
		frappe.throw(_("The workbook needs a Course_Plan sheet, a Categories sheet, or both."))
	ignored = sorted(file_sheet_name(s) for s in rows if s not in SHEETS)
	return {s: rows.get(s, []) for s in SHEETS}, ignored


# --------------------------------------------------------------------------- compare with the plan


def _provided(values: dict, row: dict, kind: str) -> dict:
	"""Only the cells the row fills in: an empty cell keeps the stored value."""
	out = {
		k: v for k, v in values.items() if v not in (None, "") and not (isinstance(v, int | float) and v == 0)
	}
	if kind == "Sections":
		if not col(row, "term_id"):
			out.pop("term_id", None)  # section_values() fills FULL for an empty cell
	return out


def _same(a, b) -> bool:
	if isinstance(a, int | float) or isinstance(b, int | float):
		try:
			return float(a or 0) == float(b or 0)
		except TypeError, ValueError:
			return False
	return str(a or "").strip().lower() == str(b or "").strip().lower()


def _plan_index(plan: str) -> dict[str, dict]:
	cats = frappe.get_all(
		"TT Category", filters={"plan": plan}, fields=["name", *CATEGORY_FIELDS], limit_page_length=0
	)
	secs = frappe.get_all(
		"TT Section",
		filters={"plan": plan},
		fields=["name", "section_key", *SECTION_FIELDS],
		limit_page_length=0,
	)
	return {
		"Categories": {(c.category_id or "").lower(): c for c in cats},
		"Sections": {s.section_key: s for s in secs},
	}


def _plan_items(plan: str, rows: dict[str, list[dict]]) -> list[dict]:
	"""One item per row: {sheet, row, key, action: add|update|same|error, values, changes, message}."""
	index = _plan_index(plan)
	items, seen = [], {s: set() for s in SHEETS}
	for sheet in SHEETS:
		for n, r in enumerate(rows[sheet], start=2):  # row 1 is the header
			item = {
				"sheet": file_sheet_name(sheet),
				"row": n,
				"key": "",
				"action": "error",
				"values": {},
				"changes": [],
				"message": "",
			}
			items.append(item)
			try:
				if sheet == "Categories":
					values = category_values(r)
					key = (values["category_id"] or "").lower()
					label = values["category_id"]
					if not key:
						continue  # blank row
				else:
					code, num = col(r, "course_code"), col(r, "section_number") or "1"
					if not code:
						continue
					key = section_key(code, num)
					values = section_values(r)
					label = f"{code} section {values['section_number']}"
			except ValueError:
				item.update(
					key=col(r, "course_code"),
					message=_("Invalid section number '{0}'.").format(col(r, "section_number")),
				)
				continue
			item.update(key=label)
			if key in seen[sheet]:
				item["message"] = _("Appears more than once in this file; only the first row is used.")
				continue
			seen[sheet].add(key)
			current = index[sheet].get(key)
			given = _provided(values, r, sheet)
			if not current:
				item.update(action="add", values=values)
				continue
			if sheet == "Sections" and current.get("serial_no"):
				given.pop("serial_no", None)  # an SI no, once set, does not change (APU workflow doc)
			changes = [k for k, v in given.items() if not _same(v, current.get(k))]
			item.update(
				action="update" if changes else "same",
				values={k: given[k] for k in changes},
				changes=changes,
				name=current.name,
			)
	return [i for i in items if i["key"] or i["action"] == "error" and i["message"]]


def _merged_rows(plan: str, rows: dict[str, list[dict]]) -> dict[str, list[dict]]:
	"""The plan's rows as they will be after the upload, for the upload validations."""
	merged = plan_rows(plan)
	by_key = {}
	for r in merged.get("Sections", []):
		try:
			by_key[section_key(col(r, "course_code"), col(r, "section_number") or "1")] = r
		except ValueError:
			continue
	for r in rows["Sections"]:
		try:
			k = section_key(col(r, "course_code"), col(r, "section_number") or "1")
		except ValueError:
			continue
		if col(r, "course_code"):
			by_key[k] = {**by_key.get(k, {}), **{h: v for h, v in r.items() if v not in (None, "")}}
	merged["Sections"] = list(by_key.values())
	cats = {(col(r, "ID", "id") or col(r, "Name")).lower(): r for r in merged.get("Categories", [])}
	for r in rows["Categories"]:
		cid = (col(r, "ID", "id") or col(r, "Name")).lower()
		if cid:
			cats[cid] = {**cats.get(cid, {}), **{h: v for h, v in r.items() if v not in (None, "")}}
	merged["Categories"] = list(cats.values())
	return merged


def _school_note(items: list[dict]) -> list[dict]:
	"""Mark Course_Plan rows a school-limited uploader may not change (the server refuses them on import too)."""
	access = school_access()
	if access is None:
		return items
	mine = set(access["edit"])
	for i in items:
		if i["sheet"] != file_sheet_name("Sections") or i["action"] not in ("add", "update"):
			continue
		school = (i["values"].get("school") or i.get("current_school") or "").strip().upper()
		if school not in mine:
			i.update(
				action="error",
				message=_("School {0} is not yours; you can upload courses of {1}.").format(
					school or _("(blank)"), ", ".join(sorted(mine)) or _("no school")
				),
			)
	return items


# --------------------------------------------------------------------------- endpoints


@frappe.whitelist(methods=["GET"])
def preview(plan: str, file_url: str) -> dict:
	"""What an upload would add and change, row problems, and the upload validations on the combined data."""
	_check_upload(plan)
	rows, ignored = _read(file_url)
	items = _plan_items(plan, rows)
	current_school = {
		s.name: s.school
		for s in frappe.get_all(
			"TT Section", filters={"plan": plan}, fields=["name", "school"], limit_page_length=0
		)
	}
	for i in items:
		if i.get("name") in current_school:
			i["current_school"] = current_school[i["name"]]
	items = _school_note(items)
	counts = {
		file_sheet_name(s): dict(Counter(i["action"] for i in items if i["sheet"] == file_sheet_name(s)))
		for s in SHEETS
	}
	campus = frappe.db.get_value("TT Plan", plan, "campus")
	issues = validate_rows(_merged_rows(plan, rows), campus)
	return {
		"sheets": {file_sheet_name(s): len(rows[s]) for s in SHEETS},
		"ignored_sheets": ignored,
		"counts": counts,
		"rows": [
			{k: i[k] for k in ("sheet", "row", "key", "action", "changes", "message")}
			for i in items
			if i["action"] != "same"
		][:500],
		"issues": issues,
		"errors": sum(1 for i in issues if i["level"] == "error"),
		"campus": campus,
	}


@frappe.whitelist(methods=["POST"])
def import_upload(plan: str, file_url: str) -> dict:
	"""Add new and update existing categories and courses, then fill programmes, rooms and faculty from Master Data."""
	_check_upload(plan)
	rows, _ignored = _read(file_url)
	counts: Counter = Counter()
	skipped: list[str] = []
	frappe.local.tt_auto_faculty = []
	frappe.local.tt_masters = {}  # Master Data loaded once for every row's checks
	frappe.local.tt_upload_logging = True  # uploaded Course_Plan rows go to the other office for verification
	try:
		_import_items(plan, rows, counts, skipped)
	finally:
		frappe.local.tt_upload_logging = False
		frappe.local.tt_masters = None
	if added := ensure_categories(plan):
		counts["Categories added from courses"] = added
	auto = getattr(frappe.local, "tt_auto_faculty", None) or []
	frappe.local.tt_auto_faculty = []
	if auto:
		counts["Faculty added from courses"] = len(set(auto))
	filled = fill_from_master(plan)
	counts.update({k: v for k, v in filled.items() if isinstance(v, int) and v})
	frappe.db.set_value(
		"TT Plan", plan, {"readiness": None, "readiness_checked_on": None}, update_modified=True
	)
	return {
		"counts": dict(counts),
		"skipped": skipped,
		"notes": filled.get("notes", []),
		"faculty_added": sorted(set(auto)),
		"faculty_to_check": faculty_to_check(plan),
	}


def _import_items(plan: str, rows: dict, counts: Counter, skipped: list[str]) -> None:
	"""Write the upload's rows one by one; a row that fails is skipped with its reason, the rest go in."""
	doctype = {"Categories": "TT Category", "Course_Plan": "TT Section"}
	for item in _plan_items(plan, rows):
		where = f"{item['sheet']} row {item['row']} ({item['key']})"
		if item["action"] == "error":
			skipped.append(f"{where}: {item['message']}")
			continue
		if item["action"] == "same":
			counts[f"{item['sheet']} unchanged"] += 1
			continue
		dt = doctype[item["sheet"]]
		frappe.db.savepoint("tt_course_plan_row")
		try:
			if item["action"] == "add":
				doc = frappe.get_doc({"doctype": dt, "plan": plan, **item["values"]})
				doc.insert()
			else:
				doc = frappe.get_doc(dt, item["name"])
				doc.update(item["values"])
				doc.save()
			counts[f"{item['sheet']} {'added' if item['action'] == 'add' else 'updated'}"] += 1
		except (frappe.ValidationError, frappe.PermissionError) as e:
			frappe.db.rollback(save_point="tt_course_plan_row")
			frappe.clear_last_message()
			skipped.append(f"{where}: {frappe.utils.strip_html(str(e))}")


def ensure_categories(plan: str) -> int:
	"""Every category the plan's courses use gets a Category record (APU workflow: categories populate from the
	Course Plan). New ones have no Scheduling_Type yet, so generation asks the PO to set it."""
	have = {(c or "").lower() for c in frappe.get_all("TT Category", filters={"plan": plan}, pluck="category_id")}
	used = sorted({c.strip() for c in frappe.get_all("TT Section", filters={"plan": plan}, pluck="category", distinct=True) if c and c.strip()})
	added = 0
	for cid in used:
		if cid.lower() in have:
			continue
		doc = frappe.get_doc({"doctype": "TT Category", "plan": plan, "category_id": cid, "category_name": cid, "choice_type": ""})
		doc.flags.tt_system = True  # a consequence of the upload, not a person's edit: no school check or verification
		# system step of the upload: the uploader may add courses without having rights on categories
		doc.insert(ignore_permissions=True)
		have.add(cid.lower())
		added += 1
	return added


def faculty_to_check(plan: str) -> int:
	"""Faculty on the plan's courses whose busy slots nobody has marked yet."""
	on_courses = {
		f.lower()
		for ids in frappe.get_all("TT Section", filters={"plan": plan}, pluck="faculty_ids")
		for f in split_list(ids or "")
	}
	unchecked = frappe.get_all("TT Faculty", filters={"plan": plan, "availability_checked": 0}, pluck="faculty_id")
	return sum(1 for f in unchecked if (f or "").lower() in on_courses)


# --------------------------------------------------------------------------- master data -> plan


def fill_from_master(plan: str) -> dict:
	"""Add what the plan's courses need from the campus Master Data: programmes they use and the campus rooms.

	Existing plan records are not changed (their availability is set per cycle). This is derived data the
	uploader does not choose, so it is inserted as a system action; the school rule is not applied to it.
	"""
	campus = frappe.db.get_value("TT Plan", plan, "campus")
	out: dict = {"Programmes added from Master Data": 0, "Rooms added from Master Data": 0, "notes": []}
	if not campus:
		out["notes"].append(
			_("This semester plan has no campus, so nothing was taken from Master Data. Set the campus in Semester plan setup.")
		)
		return out

	sections = frappe.get_all(
		"TT Section", filters={"plan": plan}, fields=["program_ids", "school", "term_id"], limit_page_length=0
	)
	used: dict[str, str] = {}
	for s in sections:
		for p in split_list(s.program_ids or "", upper=True):
			used.setdefault(p, (s.school or "").upper())
	have = set(frappe.get_all("TT Programme", filters={"plan": plan}, pluck="program_id"))
	masters = {
		m.program_id.upper(): m
		for m in frappe.get_all(
			"TT Programme Master",
			filters={"campus": campus, "disabled": 0},
			fields=["program_id", "program_name", "school"],
		)
	}
	school_code = dict(
		frappe.get_all("TT School", filters={"campus": campus}, fields=["name", "school_code"], as_list=True)
	)
	for pid, section_school in sorted(used.items()):
		if pid in have:
			continue
		m = masters.get(pid)
		_system_insert("TT Programme", plan, {
			"program_id": pid, "program_name": (m.program_name if m else "") or pid,
			"school": (school_code.get(m.school) if m and m.school else "") or section_school,
		})  # fmt: skip
		out["Programmes added from Master Data"] += 1

	have_rooms = set(frappe.get_all("TT Room", filters={"plan": plan}, pluck="room_id"))
	for r in frappe.get_all(
		"TT Room Master", filters={"campus": campus, "disabled": 0},
		fields=["room_id", "room_name", "building", "room_type", "capacity", "lab_type", "layouts"], order_by="room_id asc",
	):  # fmt: skip
		if r.room_id in have_rooms:
			continue
		try:
			_system_insert(
				"TT Room",
				plan,
				{**r, "room_name": r.room_name or r.room_id, **{d: "ALL" for d in DAY_FIELDS}},
			)
			out["Rooms added from Master Data"] += 1
		except frappe.ValidationError as e:
			frappe.clear_last_message()
			out["notes"].append(
				_("Room {0} was not added: {1}").format(r.room_id, frappe.utils.strip_html(str(e)))
			)

	terms = set(frappe.get_all("TT Term", filters={"plan": plan}, pluck="term_id"))
	missing_terms = sorted({(s.term_id or "FULL").upper() for s in sections} - terms - {"FULL"})
	if missing_terms:
		out["notes"].append(
			_("Add these terms with their dates in Semester plan setup: {0}").format(", ".join(missing_terms))
		)
	return out


def _system_insert(doctype: str, plan: str, values: dict):
	frappe.db.savepoint("tt_master_fill")
	doc = frappe.get_doc({"doctype": doctype, "plan": plan, **values})
	doc.flags.tt_system = True  # school_scope skips derived records
	try:
		# system action: copies campus Master Data into the cycle for an uploader who may not create rooms/programmes
		doc.insert(ignore_permissions=True)
	except frappe.ValidationError:
		frappe.db.rollback(save_point="tt_master_fill")
		raise


@frappe.whitelist(methods=["GET"])
def download(plan: str):
	"""The cycle's Course_Plan and Categories as an upload-ready workbook (empty sheets when there is no data yet)."""
	from timetable_app.api.data_io import _send, plan_sheet_columns
	from timetable_app.engine.workbook import to_file_sheets, write_workbook

	check_plan(plan)
	rows = plan_rows(plan)
	cols = plan_sheet_columns(plan)
	sheets = {
		name: (cols[name], [[r.get(c) for c in cols[name]] for r in rows.get(name, [])])
		for name in ("Sections", "Categories")
	}
	_send(f"{frappe.scrub(plan)}_course_plan.xlsx", write_workbook(to_file_sheets(sheets)))


# --------------------------------------------------------------------------- sample template

# Course_Plan columns: (what to enter, example). Same order and names as the upload reads.
COURSE_PLAN_HELP = {
	"SI no": ("Required. Serial number of the row; it never changes once uploaded.", "1"),
	"Course_ID": ("Required. The course code.", "DEV101"),
	"section_number": ("Section number, 1 if the course has one section. Course_ID + section must be unique.", "1"),
	"Course_Title": ("Course name.", "Development Theory"),
	"category": ("A category ID from the Categories sheet or the term's Course categories.", "CORE"),
	"faculty_id": ("Faculty emails, comma separated. New faculty are added to Faculty availability with every slot free.", "jane.doe@example.edu"),
	"theory_durations": ("Theory sessions per week, as slots per session. 1,1 = two single-slot sessions.", "1,1"),
	"lab_durations": ("Lab sessions per week, same format. Leave empty for none.", ""),
	"required_room_capacity": ("Seats needed.", "40"),
	"preferred_theory_layouts": ("Optional room layouts, comma separated.", ""),
	"preferred_theory_buildings": ("Optional buildings, comma separated.", ""),
	"required_lab_type": ("Lab type the lab sessions need.", ""),
	"required_cohorts": ("Cohorts that must attend, comma separated (from Master Data).", "MADEV26"),
	"optional_cohorts": ("Cohorts that may attend.", ""),
	"allowed_slots": ("Optional: only these start slots (0 = first slot of the day).", ""),
	"allowed_days": ("Optional: only these days, e.g. 0,2,4 (0 = first teaching day).", ""),
	"preferred_slot": ("Optional preferred slots.", ""),
	"program_ids": ("Programme IDs, comma separated (from Master Data).", "MADEV"),
	"term_id": ("Sub-term ID, or FULL for the whole term.", "FULL"),
	"Start date": ("Optional, for a course shorter than the term.", ""),
	"End date": ("Optional.", ""),
	"preferred_lab_buildings": ("Optional.", ""),
	"preferred_lab_layouts": ("Optional.", ""),
	"school": ("School code (from Master Data).", "SOD"),
	"Remarks": ("Notes for the timetable team.", ""),
	"Credits": ("Course credits.", "4"),
	"Group": ("Optional group name.", ""),
}
CATEGORY_HELP = {
	"Name": ("Category name.", "Core"),
	"ID": ("Required. Used in the Course_Plan category column.", "CORE"),
	"Scheduling_Type": ("NONE, CONSTRAINED, COMPLETE, GROUPED, VIRTUAL_STAFFED or VIRTUAL_OPEN.", "NONE"),
	"Scheduling_Count": ("For GROUPED and similar types: how many to choose.", ""),
	"allowed_slots": ("Optional.", ""),
	"allowed_days": ("Optional.", ""),
	"preferred_slot": ("Optional.", ""),
}


def _example_values(plan: str) -> dict:
	"""Example cells from this term's campus Master Data where there is some: one programme, its school and cohort."""
	campus = frappe.db.get_value("TT Plan", plan, "campus")
	out = {}
	if not campus:
		return out
	prog = frappe.get_all("TT Programme Master", filters={"campus": campus, "disabled": 0}, fields=["name", "program_id", "school"], order_by="program_id asc", limit=1)
	if prog:
		out["program_ids"] = prog[0].program_id
		cohort = frappe.get_all("TT Cohort", filters={"campus": campus, "programme": prog[0].name}, pluck="cohort_id", order_by="cohort_id asc", limit=1)
		out["required_cohorts"] = cohort[0] if cohort else ""
	school = frappe.db.get_value("TT School", prog[0].school, "school_code") if prog and prog[0].school else None
	school = school or next(iter(frappe.get_all("TT School", filters={"campus": campus}, pluck="school_code", order_by="school_code asc", limit=1)), None)
	if school:
		out["school"] = school
	faculty = frappe.get_all("TT Faculty Master", filters={"campus": campus, "disabled": 0}, pluck="faculty_id", order_by="faculty_id asc", limit=1)
	if faculty:
		out["faculty_id"] = faculty[0]
	category = frappe.get_all("TT Category", filters={"plan": plan}, pluck="category_id", order_by="category_id asc", limit=1)
	if category:
		out["category"] = category[0]
	return out  # fmt: skip


@frappe.whitelist(methods=["GET"])
def download_template(plan: str):
	"""An empty Course_Plan + Categories workbook to fill in, with an example and a column guide.

	The example and guide are on their own sheets, which the upload never reads, so an unchanged template adds nothing.
	"""
	from timetable_app.api.data_io import _send
	from timetable_app.engine.workbook import write_workbook

	check_plan(plan)
	ex = {**{k: v[1] for k, v in COURSE_PLAN_HELP.items()}, **_example_values(plan)}
	cats = {k: v[1] for k, v in CATEGORY_HELP.items()}
	if ex.get("category") and ex["category"] != "CORE":
		cats = {}  # the example uses one of this term's own categories
	guide = [["Sheet", "Column", "What to enter", "Example"]]
	guide += [["Course_Plan", c, h[0], ex.get(c, "")] for c, h in COURSE_PLAN_HELP.items()]
	guide += [["Categories", c, h[0], h[1]] for c, h in CATEGORY_HELP.items()]
	sheets = {
		"Course_Plan": (list(COURSE_PLAN_HELP), []),
		"Categories": (list(CATEGORY_HELP), []),
		"How to fill": (guide[0], [
			["", "", "Fill the Course_Plan sheet (one row per section) and, if you need new categories, the Categories sheet.", ""],
			["", "", "The example sheets and this sheet are never imported. Empty cells keep what the app already has.", ""],
			*guide[1:],
		]),
		"Course_Plan example": (list(COURSE_PLAN_HELP), [[ex.get(c, "") for c in COURSE_PLAN_HELP]]),
	}  # fmt: skip
	if cats:
		sheets["Categories example"] = (list(CATEGORY_HELP), [[cats[c] for c in CATEGORY_HELP]])
	_send(f"{frappe.scrub(plan)}_course_plan_template.xlsx", write_workbook(sheets))
