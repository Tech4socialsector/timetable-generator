"""Session / boot info and plan overview for the SPA."""

from __future__ import annotations

import frappe

from timetable_app.api.common import (
	check_plan,
	course_plan_faculty,
	is_manager,
	loads,
	split_list,
	week_payload,
)
from timetable_app.api.review import _hhmm
from timetable_app.api.scheduler import can_edit_preferences
from timetable_app.school_scope import school_access
from timetable_app.timetable_generator.doctype.tt_settings.tt_settings import get_appearance
from timetable_app.timetable_generator.utils import plan_week

APP_ROLES = {"Timetable Super Admin", "Timetable Admin", "Timetable Manager", "Timetable Approver", "Timetable Viewer", "System Manager"}
WRITE_DOCTYPES = ("TT Section", "TT Faculty", "TT Room", "TT Category", "TT Meeting", "TT Term", "TT Programme", "TT Plan",
                  "TT Programme Master", "TT Cohort", "TT Faculty Master", "TT Room Master", "TT Time Slot", "TT School", "TT Campus",
                  "TT Holiday", "TT Room Booking")


def has_app_permission() -> bool:
	return frappe.session.user != "Guest" and bool(set(frappe.get_roles()) & APP_ROLES)


@frappe.whitelist()
def get_session() -> dict:
	roles = set(frappe.get_roles())
	user = frappe.session.user
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"user_image": frappe.db.get_value("User", user, "user_image"),
		"roles": sorted(roles & APP_ROLES),
		"is_manager": is_manager(),
		"is_approver": bool(roles & {"Timetable Approver", "System Manager"}),
		# Users & access page: permission management, which only a System Manager may do (api/roles.py checks it again)
		"can_manage_access": bool(roles & {"System Manager", "Timetable Super Admin", "Timetable Admin"}),
		# role rights (permission grids) and app roles stay with the System Manager
		"can_manage_roles": "System Manager" in roles,
		# Rules & preferences: programme office, or a school PO with edit access (api/scheduler.py checks again)
		"can_edit_preferences": can_edit_preferences(),
		"has_access": has_app_permission(),
		"appearance": get_appearance(),
		# school-role holders edit only their own school's records (school_scope.py); null = not limited
		"school_access": school_access(),
		# Timetable DocTypes this person may change at all, from the role permission table
		"write_doctypes": [dt for dt in WRITE_DOCTYPES if frappe.has_permission(dt, "write")],
	}


@frappe.whitelist()
def list_plans() -> list[dict]:
	plans = frappe.get_list(
		"TT Plan",
		fields=["name", "plan_name", "campus", "academic_year", "career", "start_date", "end_date", "status", "active_version", "modified"],
		order_by="modified desc",
		limit_page_length=0,
	)
	for p in plans:
		p["sections"] = frappe.db.count("TT Section", {"plan": p.name})
		p["faculty"] = frappe.db.count("TT Faculty", {"plan": p.name})
		p["rooms"] = frappe.db.count("TT Room", {"plan": p.name})
		p["versions"] = frappe.db.count("TT Version", {"plan": p.name})
		p["completed"] = frappe.db.count("TT Version", {"plan": p.name, "run_status": "Completed"})
		p["running"] = bool(frappe.db.exists("TT Version", {"plan": p.name, "run_status": ("in", ["Queued", "Running"])}))
		ready = loads(frappe.db.get_value("TT Plan", p.name, "readiness"), None)
		# progress through the 8-step workflow, for the plan card
		p["progress"] = sum([
			bool(p.start_date and p.end_date),
			p["sections"] > 0 and p["rooms"] > 0 and p["faculty"] > 0,
			bool(ready and ready.get("ok")),
			bool(ready and ready.get("ok")),
			p["completed"] > 0,
			bool(frappe.db.exists("TT Version", {"plan": p.name, "approval_status": ("in", ["Submitted", "Approved"])})),
			bool(p.active_version),
			bool(p.active_version),
		])  # fmt: skip
	return plans


@frappe.whitelist()
def get_overview(plan: str) -> dict:
	check_plan(plan)
	doc = frappe.get_doc("TT Plan", plan)
	counts = {
		dt: frappe.db.count(dt, {"plan": plan})
		for dt in ("TT Programme", "TT Term", "TT Category", "TT Room", "TT Faculty", "TT Meeting", "TT Section")
	}
	versions = frappe.get_all(
		"TT Version",
		filters={"plan": plan},
		fields=["name", "version_label", "run_status", "approval_status", "objective", "hard_issues", "soft_issues", "entries_count", "creation", "source"],
		order_by="creation desc",
		limit=5,
	)
	readiness = loads(doc.readiness, None)
	running = next((v.name for v in versions if v.run_status in ("Queued", "Running")), None)
	has_data = counts["TT Section"] > 0 and counts["TT Room"] > 0 and counts["TT Faculty"] > 0
	steps = [
		{"key": "setup", "label": "Setup", "route": "PlanSetup", "done": bool(doc.start_date and doc.end_date and counts["TT Term"])},
		{"key": "data", "label": "Data", "route": "Sections", "done": has_data},
		{"key": "validate", "label": "Validation", "route": "Generate", "done": bool(readiness and readiness.get("ok"))},
		{"key": "rules", "label": "Rules", "route": "Rules", "done": bool(readiness and readiness.get("ok"))},
		{"key": "generate", "label": "Generate", "route": "Generate", "done": any(v.run_status == "Completed" for v in versions)},
		{"key": "review", "label": "Review", "route": "Versions", "done": any(v.approval_status in ("Submitted", "Approved") for v in versions)},
		{"key": "finalise", "label": "Finalise", "route": "Versions", "done": bool(doc.active_version)},
		{"key": "outputs", "label": "Outputs", "route": "Reports", "done": bool(doc.active_version)},
	]
	current = next((s for s in steps if not s["done"]), None)
	if current:
		current["current"] = True
	return {
		"badges": _nav_badges(plan, doc.active_version, versions),
		"plan": {k: doc.get(k) for k in ("name", "plan_name", "campus", "academic_year", "plan_year", "plan_month", "career", "start_date", "end_date", "status", "active_version", "time_limit", "frozen", "require_verification")},
		"slots": [{"slot_index": s.slot_index, "label": s.label, "start_time": _hhmm(s.start_time), "end_time": _hhmm(s.end_time), "regular": s.regular} for s in doc.slots],
		"week": week_payload(plan),
		"counts": counts,
		"versions": versions,
		"readiness": {**{k: readiness.get(k) for k in ("ok", "errors", "warnings", "checked_on", "stats")}, "top": _top_issues(readiness)} if readiness else None,
		"running": running,
		"steps": steps,
		"is_manager": is_manager(),
	}


def _nav_badges(plan: str, active_version: str | None, versions: list) -> dict:
	"""Counts shown next to the side-menu links."""
	day_fields = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
	# only faculty on the Course Plan are shown for the cycle (APU workflow: Faculty Availability screen)
	in_plan = course_plan_faculty(plan)
	faculty = [
		f for f in frappe.get_list("TT Faculty", filters={"plan": plan}, fields=["faculty_id", *day_fields], limit_page_length=0)
		if (f.faculty_id or "").lower() in in_plan
	]
	checked = active_version or next((v.name for v in versions if v.run_status == "Completed"), None)
	return {
		"faculty_no_availability": sum(1 for f in faculty if not any((f.get(d) or "").strip() for d in day_fields)),
		"faculty_in_course_plan": len(faculty),
		"submitted": frappe.db.count("TT Version", {"plan": plan, "approval_status": "Submitted"}),
		"hard_issues": (frappe.db.get_value("TT Version", checked, "hard_issues") or 0) if checked else 0,
		"changes_pending": frappe.db.count("TT Change", {"plan": plan, "status": "Pending"}),
		"requests_open": frappe.db.count("TT Change Request", {"plan": plan, "status": "Open"}),
	}


ISSUE_ROUTES = {"Sections": "Sections", "Faculty": "Faculty", "Rooms": "Rooms", "Categories": "Categories",
				"Meeting Slots": "Meetings", "Programs": "PlanSetup", "Terms": "PlanSetup"}  # fmt: skip
ACTIVITY_DOCTYPES = {"TT Section": "Course", "TT Faculty": "Faculty", "TT Room": "Room", "TT Meeting": "Meeting", "TT Version": "Version"}


@frappe.whitelist(methods=["GET"])
def get_dashboard(plan: str) -> dict:
	"""Figures for the Overview page that other pages do not need."""
	check_plan(plan)
	week = plan_week(plan)
	sections = frappe.get_list(
		"TT Section", filters={"plan": plan},
		fields=["required_cohorts", "optional_cohorts", "theory_durations", "lab_durations"], limit_page_length=0,
	)  # fmt: skip
	cohorts, sessions = set(), 0
	for s in sections:
		cohorts.update(split_list(s.required_cohorts or "", upper=True))
		cohorts.update(split_list(s.optional_cohorts or "", upper=True))
		sessions += len(split_list(s.theory_durations or "")) + len(split_list(s.lab_durations or ""))
	rooms = frappe.get_list("TT Room", filters={"plan": plan}, fields=["room_id", "room_name", "room_type", "capacity"], limit_page_length=0)

	versions = frappe.get_list(
		"TT Version", filters={"plan": plan, "run_status": "Completed"},
		fields=["name", "version_label", "approval_status", "objective", "hard_issues", "soft_issues", "entries_count"],
		order_by="creation asc", limit_page_length=0,
	)  # fmt: skip
	active_name = frappe.db.get_value("TT Plan", plan, "active_version")
	active = next((v for v in versions if v.name == active_name), versions[-1] if versions else None)

	room_use = []
	if active:
		booked: dict[str, int] = {}
		for e in frappe.get_list("TT Entry", filters={"version": active.name}, fields=["room_id", "duration"], limit_page_length=0):
			if e.room_id:
				booked[e.room_id] = booked.get(e.room_id, 0) + (e.duration or 1)
		names = {r.room_id: r.room_name or r.room_id for r in rooms}
		room_use = sorted(
			({"room": names.get(k, k), "slots": n, "pct": round(100 * n / week.total)} for k, n in booked.items()),
			key=lambda r: -r["slots"],
		)[:6]

	activity = []
	for dt, kind in ACTIVITY_DOCTYPES.items():
		title = {"TT Section": "course_code", "TT Faculty": "faculty_name", "TT Room": "room_id", "TT Meeting": "description", "TT Version": "version_label"}[dt]
		for r in frappe.get_list(dt, filters={"plan": plan}, fields=["name", title, "modified", "modified_by", "creation"], order_by="modified desc", limit_page_length=7):
			verb = "added" if str(r.creation)[:19] == str(r.modified)[:19] else "updated"
			activity.append({"at": r.modified, "by": frappe.utils.get_fullname(r.modified_by), "message": f"{kind} {r.get(title) or r.name} {verb}"})
	activity.sort(key=lambda a: a["at"], reverse=True)

	return {
		"cohorts": len(cohorts),
		"sessions": sessions,
		"slots_per_day": week.slots_per_day,
		"labs": sum(1 for r in rooms if r.room_type == "LAB"),
		"seats": sum(r.capacity or 0 for r in rooms),
		"active": active,
		"trend": [{k: v[k] for k in ("name", "version_label", "objective", "soft_issues", "hard_issues")} for v in versions[-12:]],
		"room_use": room_use,
		"week_slots": week.total,
		"activity": activity[:7],
	}


SEARCH_LIMIT = 6


@frappe.whitelist(methods=["GET"])
def search(plan: str, q: str) -> list[dict]:
	"""Top-bar search over a plan's courses, faculty, rooms and cohorts."""
	check_plan(plan)
	q = (q or "").strip()
	if len(q) < 2:
		return []
	like = f"%{q}%"
	out = []
	in_plan = course_plan_faculty(plan)
	for s in frappe.get_list(
		"TT Section",
		filters={"plan": plan},
		or_filters={"course_code": ["like", like], "course_name": ["like", like], "section_key": ["like", like]},
		fields=["section_key", "course_code", "section_number", "course_name"],
		limit_page_length=SEARCH_LIMIT,
	):
		out.append({"kind": "Course", "label": f"{s.course_code}·{s.section_number} {s.course_name or ''}".strip(), "route": "Sections", "q": s.course_code})
	for f in frappe.get_list(
		"TT Faculty",
		filters={"plan": plan},
		or_filters={"faculty_name": ["like", like], "faculty_id": ["like", like]},
		fields=["faculty_id", "faculty_name"],
		limit_page_length=SEARCH_LIMIT * 3,
	):
		if (f.faculty_id or "").lower() not in in_plan or sum(1 for o in out if o["kind"] == "Faculty") >= SEARCH_LIMIT:
			continue  # not on the Course Plan, so not shown on the Faculty page either
		out.append({"kind": "Faculty", "label": f.faculty_name or f.faculty_id, "route": "Faculty", "q": f.faculty_id})
	for r in frappe.get_list(
		"TT Room",
		filters={"plan": plan},
		or_filters={"room_id": ["like", like], "room_name": ["like", like], "building": ["like", like]},
		fields=["room_id", "room_name", "building"],
		limit_page_length=SEARCH_LIMIT,
	):
		out.append({"kind": "Room", "label": " · ".join(x for x in (r.room_name or r.room_id, r.building) if x), "route": "Rooms", "q": r.room_id})
	return out


def _top_issues(readiness: dict, n: int = 6) -> list[dict]:
	groups: dict[tuple, dict] = {}
	for i in readiness.get("issues") or []:
		key = (i.get("level"), i.get("code"))
		g = groups.setdefault(key, {"level": i.get("level"), "code": i.get("code"), "count": 0, "sample": i.get("message"), "route": "MasterData" if i.get("code") == "no_master_data" else ISSUE_ROUTES.get(i.get("sheet"), "Generate")})
		g["count"] += 1
	return sorted(groups.values(), key=lambda g: (g["level"] != "error", -g["count"]))[:n]
