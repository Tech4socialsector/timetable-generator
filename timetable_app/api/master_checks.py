"""Upload validations of a cycle's input against itself and the campus Master Data.

Runs on workbook rows in the internal format (``read_workbook`` / ``plan_rows``), so the same checks
apply to the Bulk upload preview and to the readiness check. Rules (APU functional workflow, Part 2):

1. Course_Plan category exists in Categories       -> already checked by ScenarioBuilder (unknown_category)
2. Category with Scheduling_Type/Count is used     -> category_unused
3. A category belongs to one school only           -> category_multi_school
4. Room capacity fits the Room Master              -> room_capacity_master, room_not_in_master
5. Lab capacity fits the Room Master               -> lab_capacity_master
6. Room building / layout exist in the Room Master -> room_attr_master
7. Lab building / type / layout exist              -> lab_attr_master
8. Schools, programmes, cohorts exist in masters   -> unknown_school, unknown_programme_master, unknown_cohort

Rules 4-8 need Master Data. When the campus has none, they are skipped with one warning.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import frappe

from timetable_app.engine.scenario_builder import VIRTUAL_TYPES, col, normalise_choice_type, section_key, split_list, text

PLAN_SHEET = "Sections"  # shown as Course_Plan


def _issue(level, code, message, sheet, ref=""):
	return {"level": level, "code": code, "message": message, "sheet": sheet, "ref": ref}


def _num(v) -> int:
	try:
		return int(float(text(v) or 0))
	except ValueError:
		return 0


@dataclass
class Masters:
	campus: str
	schools: set = field(default_factory=set)
	programmes: set = field(default_factory=set)
	cohorts: set = field(default_factory=set)
	rooms: list = field(default_factory=list)  # [{room_id, room_type, capacity, building, lab_type, layouts:set}]

	@property
	def empty(self) -> bool:
		return not (self.schools or self.programmes or self.cohorts or self.rooms)


def load_masters(campus: str | None) -> Masters | None:
	"""Enabled master records of a campus (matched by name, ignoring case). None when the campus is unknown."""
	if not campus:
		return None
	name = next((c for c in frappe.get_all("TT Campus", pluck="name") if c.lower() == campus.strip().lower()), None)
	if not name:
		return None

	def codes(dt, f):
		return {str(v).upper() for v in frappe.get_all(dt, filters={"campus": name, "disabled": 0}, pluck=f, limit_page_length=0) if v}

	rooms = [
		{**r, "room_type": (r.room_type or "CLASSROOM").upper(), "building": (r.building or "").upper(),
		 "lab_type": (r.lab_type or "").upper(), "layouts": set(split_list(r.layouts or "", upper=True))}
		for r in frappe.get_all("TT Room Master", filters={"campus": name, "disabled": 0},
								fields=["room_id", "room_type", "capacity", "building", "lab_type", "layouts"], limit_page_length=0)
	]  # fmt: skip
	return Masters(name, codes("TT School", "school_code"), codes("TT Programme Master", "program_id"), codes("TT Cohort", "cohort_id"), rooms)


def _sid(r) -> str:
	code, num = col(r, "course_code"), col(r, "section_number") or "1"
	try:
		return section_key(code, num)
	except ValueError:
		return code


def _upper_list(r, *names) -> list[str]:
	# tolerate list-looking cells such as ['MADEV26', 'MAEDU26']
	return [v.strip("[]'\" ") for v in split_list(col(r, *names), upper=True) if v.strip("[]'\" ")]


def category_checks(rows: dict) -> list[dict]:
	"""Rules 2 and 3: they need only the workbook."""
	issues = []
	sections = rows.get(PLAN_SHEET) or []
	used: dict[str, set] = {}
	for r in sections:
		cat = col(r, "category").lower()
		if cat:
			used.setdefault(cat, set())
			school = col(r, "school").strip().upper()
			if school:
				used[cat].add(school)
	for r in rows.get("Categories") or []:
		cid = col(r, "ID", "id") or col(r, "Name")
		if not cid or cid.lower() in used:
			continue
		ctype = normalise_choice_type(col(r, "choice_type"))
		count = _num(r.get("choice_count"))
		# a category with a real scheduling rule must be used; a plain unused one is only noted
		level = "error" if (ctype and ctype != "NONE") or count else "warning"
		issues.append(_issue(level, "category_unused", f"Category '{cid}' ({ctype or 'no Scheduling_Type'}) is not used by any course in the Course_Plan.", "Categories", cid))
	# cross-school categories (e.g. CRX) are shared on purpose
	cross = {(col(r, "ID", "id") or col(r, "Name")).lower() for r in rows.get("Categories") or [] if _num(r.get("cross_school"))}
	for cat, schools in sorted(used.items()):
		if len(schools) > 1 and cat not in cross:
			issues.append(_issue("error", "category_multi_school", f"Category '{cat}' is used by more than one school: {', '.join(sorted(schools))}. Each school needs its own categories.", PLAN_SHEET, cat))
	return issues


def _fits(rooms, *, lab: bool, buildings: list, layouts: list, lab_type: str = "") -> list:
	out = []
	for m in rooms:
		if lab and m["room_type"] not in ("LAB", "EITHER"):
			continue
		if not lab and m["room_type"] not in ("CLASSROOM", "EITHER"):
			continue
		if lab_type and m["lab_type"] != lab_type:
			continue
		if buildings and m["building"] not in buildings:
			continue
		if layouts and not (m["layouts"] & set(layouts)):
			continue
		out.append(m)
	return out


def master_checks(rows: dict, masters: Masters | None, campus_label: str = "") -> list[dict]:
	"""Rules 4-8 against the campus Master Data."""
	if masters is None or masters.empty:
		where = f"campus '{campus_label}'" if campus_label else "this plan's campus"
		return [_issue("warning", "no_master_data", f"No Master Data found for {where}, so the checks against master lists were skipped. Set the campus on the plan and fill in Master Data.", "")]
	issues = []
	types = {(col(r, "ID", "id") or col(r, "Name")).lower(): normalise_choice_type(col(r, "choice_type")) for r in rows.get("Categories") or []}
	classrooms = _fits(masters.rooms, lab=False, buildings=[], layouts=[])
	labs = _fits(masters.rooms, lab=True, buildings=[], layouts=[])
	room_buildings = {m["building"] for m in classrooms if m["building"]}
	room_layouts = set().union(*(m["layouts"] for m in classrooms)) if classrooms else set()
	lab_buildings = {m["building"] for m in labs if m["building"]}
	lab_layouts = set().union(*(m["layouts"] for m in labs)) if labs else set()
	lab_types = {m["lab_type"] for m in labs if m["lab_type"]}
	unknown = {"school": {}, "programme": {}, "cohort": {}}

	for r in rows.get(PLAN_SHEET) or []:
		sid = _sid(r)
		if not col(r, "course_code"):
			continue
		# rule 8: schools, programmes, cohorts exist
		school = col(r, "school").strip().upper()
		if school and school not in masters.schools:
			unknown["school"].setdefault(school, []).append(sid)
		for p in _upper_list(r, "program_ids", "program_id"):
			if p not in masters.programmes:
				unknown["programme"].setdefault(p, []).append(sid)
		for c in _upper_list(r, "required_cohorts", "cohorts") + _upper_list(r, "optional_cohorts"):
			if c != "ALL" and c not in masters.cohorts:
				unknown["cohort"].setdefault(c, []).append(sid)

		if types.get(col(r, "category").lower()) in VIRTUAL_TYPES:
			continue  # online: no room needed
		seats = _num(r.get("required_room_capacity"))
		has_theory = bool(split_list(col(r, "theory_durations")))
		has_lab = bool(split_list(col(r, "lab_durations")))
		t_build, t_lay = _upper_list(r, "preferred_theory_buildings"), _upper_list(r, "preferred_theory_layouts")
		l_build, l_lay = _upper_list(r, "preferred_lab_buildings"), _upper_list(r, "preferred_lab_layouts")
		l_type = col(r, "required_lab_type").strip().upper()

		if has_theory:
			# rule 6: buildings and layouts exist among master classrooms
			bad = [b for b in t_build if b not in room_buildings] + [lay for lay in t_lay if lay not in room_layouts]
			if bad:
				issues.append(_issue("error", "room_attr_master", f"{sid}: preferred theory building/layout {', '.join(bad)} is not in the Room Master.", PLAN_SHEET, sid))
			# rule 4: the seats fit at least one suitable classroom
			elif seats:
				fit = _fits(masters.rooms, lab=False, buildings=t_build, layouts=t_lay)
				biggest = max((m["capacity"] or 0 for m in fit), default=0)
				if biggest < seats:
					issues.append(_issue("error", "room_capacity_master", f"{sid} needs {seats} seats but the largest suitable classroom in the Room Master has {biggest}.", PLAN_SHEET, sid))
		if has_lab:
			# rule 7: lab type, buildings and layouts exist among master labs
			bad = ([l_type] if l_type and l_type not in lab_types else []) + [b for b in l_build if b not in lab_buildings] + [lay for lay in l_lay if lay not in lab_layouts]
			if bad:
				issues.append(_issue("error", "lab_attr_master", f"{sid}: lab type/building/layout {', '.join(bad)} is not in the Room Master.", PLAN_SHEET, sid))
			# rule 5: the seats fit at least one suitable lab
			elif seats:
				fit = _fits(masters.rooms, lab=True, buildings=l_build, layouts=l_lay, lab_type=l_type)
				biggest = max((m["capacity"] or 0 for m in fit), default=0)
				# a lab with no capacity in the Room Master is not limited (as in the solver): nothing to check against
				if biggest < seats and not any(not m["capacity"] for m in fit):
					issues.append(_issue("error", "lab_capacity_master", f"{sid} needs a lab for {seats} but the largest suitable lab in the Room Master has {biggest}.", PLAN_SHEET, sid))

	label = {"school": ("unknown_school", "School"), "programme": ("unknown_programme_master", "Programme"), "cohort": ("unknown_cohort", "Cohort")}
	for kind, found in unknown.items():
		code, noun = label[kind]
		for value, sids in sorted(found.items()):
			more = f" and {len(sids) - 3} more" if len(sids) > 3 else ""
			issues.append(_issue("error", code, f"{noun} '{value}' is not in Master Data (used by {', '.join(sids[:3])}{more}).", PLAN_SHEET, value))

	# rule 4 for the cycle's Rooms sheet: each room is a master room and does not claim more seats
	by_id = {m["room_id"].upper(): m for m in masters.rooms}
	for r in rows.get("Rooms") or []:
		rid = col(r, "id", "room_id")
		if not rid:
			continue
		m = by_id.get(rid.upper())
		cap = _num(r.get("classroom_capacity") if "classroom_capacity" in r else r.get("capacity"))
		if not m:
			issues.append(_issue("error", "room_not_in_master", f"Room '{rid}' is not in the Room Master.", "Rooms", rid))
		elif cap > (m["capacity"] or 0):
			issues.append(_issue("error", "room_capacity_master", f"Room '{rid}' has {cap} seats here but {m['capacity'] or 0} in the Room Master.", "Rooms", rid))
	return issues


# Scheduling types that use Scheduling_Count (NONE and COMPLETE do not); decision of 2026-12-08
COUNT_TYPES = {"CONSTRAINED", "GROUPED", "VIRTUAL_STAFFED", "VIRTUAL_OPEN"}
# Course_Plan columns that must be filled before a timetable is generated (APU workflow doc)
REQUIRED_FOR_GENERATION = {
	"SI no": "SI no", "course_code": "Course_ID", "section_number": "section_number", "course_name": "Course_Title",
	"category": "category", "faculty_id": "faculty_id",
}  # fmt: skip


def generation_checks(rows: dict) -> list[dict]:
	"""What the APU workflow requires before generation: the six Course_Plan columns, and Scheduling_Type (and, for types
	that use it, Scheduling_Count) on every category."""
	issues = []
	for r in rows.get(PLAN_SHEET) or []:
		missing = [label for key, label in REQUIRED_FOR_GENERATION.items() if not text(r.get(key))]
		if missing:
			ref = f"{col(r, 'course_code') or '?'} section {col(r, 'section_number') or '?'}"
			issues.append(_issue("error", "required_missing", f"{ref}: fill in {', '.join(missing)}.", PLAN_SHEET, ref))
	for r in rows.get("Categories") or []:
		cid = col(r, "ID") or col(r, "Name")
		kind = normalise_choice_type(col(r, "choice_type")) if col(r, "choice_type") else ""
		if not kind:
			issues.append(_issue("error", "scheduling_type_missing", f"Category {cid}: set its Scheduling_Type.", "Categories", cid))
		elif kind in COUNT_TYPES and not _num(col(r, "choice_count")):
			issues.append(_issue(
				"error", "scheduling_count_missing", f"Category {cid} is {kind}: set its Scheduling_Count.", "Categories", cid
			))  # fmt: skip
	return issues


def validate_rows(rows: dict, campus: str | None) -> list[dict]:
	"""All upload validations for workbook rows of a plan on ``campus``."""
	return category_checks(rows) + master_checks(rows, load_masters(campus), campus or "")


def check_section_on_save(doc) -> None:
	"""The upload validations, applied when one course is added or changed in the app (APU workflow: "These validations
	must also be enforced when updating existing data"). Errors stop the save; warnings are left to the readiness check."""
	if doc.flags.tt_system or doc.flags.skip_master_checks or frappe.flags.in_install or frappe.flags.in_migrate:
		return
	from timetable_app.api.common import section_row

	campus = frappe.db.get_value("TT Plan", doc.plan, "campus")
	cache = getattr(frappe.local, "tt_masters", None)  # set by an upload: one load for all its rows
	if cache is None:
		masters = load_masters(campus)
	else:
		masters = cache[campus] if campus in cache else cache.setdefault(campus, load_masters(campus))
	cats = [
		{"ID": c.category_id, "Name": c.category_name, "choice_type": c.choice_type, "choice_count": c.choice_count}
		for c in frappe.get_all("TT Category", filters={"plan": doc.plan}, fields=["category_id", "category_name", "choice_type", "choice_count"])
	]
	issues = master_checks({PLAN_SHEET: [section_row(doc)], "Categories": cats}, masters, campus or "")
	school = (doc.school or "").strip().upper()
	cross = doc.category and frappe.db.get_value("TT Category", {"plan": doc.plan, "category_id": doc.category}, "cross_school")
	if doc.category and school and not cross:
		others = frappe.get_all(
			"TT Section",
			filters={"plan": doc.plan, "category": doc.category, "name": ("!=", doc.name or ""), "school": ("is", "set")},
			pluck="school", distinct=True,
		)  # fmt: skip
		other = sorted({o.strip().upper() for o in others} - {school, ""})
		if other:
			issues.append(_issue("error", "category_multi_school", f"Category '{doc.category}' is already used by {', '.join(other)}. Each school needs its own categories.", PLAN_SHEET, doc.category))
	errors = [i["message"] for i in issues if i["level"] == "error"]
	if errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(m) for m in errors[:5]), title=frappe._("Check against Master Data"))
