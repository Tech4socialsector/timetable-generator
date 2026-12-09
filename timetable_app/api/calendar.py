"""Term calendar (holidays, room bookings, teaching days, contact hours) and My timetable (lookup and .ics export)."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime

from timetable_app.api.common import check_plan, check_version, entry_dicts
from timetable_app.api.review import _hhmm
from timetable_app.api.timetable_checks import current_version
from timetable_app.engine.checks import occupied
from timetable_app.timetable_generator.utils import plan_week

WEEKDAY = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
KINDS = ("cohort", "faculty", "room", "programme")


def _dates(start, end):
	d = getdate(start)
	while d <= getdate(end):
		yield d
		d += timedelta(days=1)


def _holidays(plan: str) -> dict[date, str]:
	rows = frappe.get_list("TT Holiday", filters={"plan": plan}, fields=["holiday_date", "description"], limit_page_length=0)
	return {getdate(r.holiday_date): r.description for r in rows}


def _term_ranges(plan: str, start, end) -> dict[str, tuple]:
	ranges = {"FULL": (start, end)}
	for t in frappe.get_all("TT Term", filters={"plan": plan}, fields=["term_id", "start_date", "end_date"], limit_page_length=0):
		if t.start_date and t.end_date:
			ranges[t.term_id] = (t.start_date, t.end_date)
	return ranges


def _slot_minutes(plan: str) -> list[int]:
	out = []
	for s in sorted(frappe.get_doc("TT Plan", plan).slots, key=lambda r: r.slot_index):
		try:
			a = datetime.strptime(_hhmm(s.start_time), "%H:%M")
			b = datetime.strptime(_hhmm(s.end_time), "%H:%M")
			out.append(max(0, int((b - a).total_seconds() // 60)))
		except ValueError:
			out.append(0)
	return out


def _teaching_dates(days: list[str], holidays: dict, start, end, weekday: str):
	for d in _dates(start, end):
		if d.weekday() == WEEKDAY[weekday] and weekday in days and d not in holidays:
			yield d


# --------------------------------------------------------------------------- term calendar


@frappe.whitelist(methods=["GET"])
def get_calendar(plan: str, version: str | None = None) -> dict:
	check_plan(plan)
	p = frappe.db.get_value("TT Plan", plan, ["start_date", "end_date"], as_dict=True)
	week = plan_week(plan)
	days = list(week.days)
	holidays = _holidays(plan)
	bookings = frappe.get_list(
		"TT Room Booking", filters={"plan": plan}, fields=["name", "booking_date", "slot_index", "room_id", "title"], order_by="booking_date asc", limit_page_length=0
	)
	version = version or current_version(plan)
	if version:
		check_version(version)
	entries = entry_dicts(version) if version else []
	out = {
		"start_date": p.start_date, "end_date": p.end_date, "days": days, "version": version,
		"holidays": [{"date": d, "description": n} for d, n in sorted(holidays.items())],
		"bookings": bookings, "teaching_days": [], "courses": [], "notes": [],
	}  # fmt: skip
	if not (p.start_date and p.end_date):
		out["notes"].append(_("Set the cycle's start and end dates in Semester plan setup to count teaching days and contact hours."))
		return out

	per_day = Counter(d.strftime("%a") for d in _dates(p.start_date, p.end_date) if d.strftime("%a") in days and d not in holidays)
	lost = Counter(d.strftime("%a") for d in holidays if d.strftime("%a") in days)
	out["teaching_days"] = [{"day": d, "count": per_day.get(d, 0), "holidays": lost.get(d, 0)} for d in days]

	spd = week.slots_per_day
	for b in bookings:
		day = getdate(b.booking_date).strftime("%a")
		if day in days:
			sl = days.index(day) * spd + b.slot_index
			hits = [e for e in entries if e["room_id"] == b.room_id and sl in occupied(e, spd)]
			b["clashes"] = [f"{e['session_key']} ({e['course_name'] or ''})" for e in hits]

	minutes = _slot_minutes(plan)
	ranges = _term_ranges(plan, p.start_date, p.end_date)
	courses: dict[str, dict] = defaultdict(lambda: {"sessions": 0, "weekly_minutes": 0, "total_minutes": 0, "meetings": 0})
	for e in entries:
		c = courses[e["section_key"]]
		c.update(course_code=e["course_code"], course_name=e["course_name"], term_id=e["term_id"])
		mins = sum(minutes[(e["slot_index"] + i)] for i in range(int(e["duration"] or 1)) if e["slot_index"] + i < len(minutes))
		start, end = ranges.get(e["term_id"], ranges["FULL"])
		n = sum(1 for _d in _teaching_dates(days, holidays, start, end, days[e["day_index"]]))
		c["sessions"] += 1
		c["weekly_minutes"] += mins
		c["total_minutes"] += mins * n
		c["meetings"] += n
	out["courses"] = sorted(
		[{"section_key": k, **v, "weekly_hours": round(v["weekly_minutes"] / 60, 2), "total_hours": round(v["total_minutes"] / 60, 1)} for k, v in courses.items()],
		key=lambda c: c["section_key"],
	)
	if not version:
		out["notes"].append(_("There is no timetable version yet, so contact hours can't be counted."))
	return out


# --------------------------------------------------------------------------- my timetable


@frappe.whitelist(methods=["GET"])
def get_my_context(plan: str) -> dict:
	"""Version to show, and who the signed-in person is in this cycle (a faculty member, if any)."""
	check_plan(plan)
	user = frappe.session.user
	me = frappe.get_all("TT Faculty", filters={"plan": plan, "user": user}, pluck="faculty_id", limit=1) or frappe.get_all(
		"TT Faculty", filters={"plan": plan, "faculty_id": user.lower()}, pluck="faculty_id", limit=1
	)
	meetings = frappe.get_list("TT Meeting", filters={"plan": plan}, fields=["program_id", "term_id", "meeting_slots", "description", "attendee_type"], limit_page_length=0)
	return {
		"version": current_version(plan),
		"me": {"kind": "faculty", "key": me[0]} if me else None,
		"holidays": [{"date": d, "description": n} for d, n in sorted(_holidays(plan).items())],
		"meetings": meetings,
	}


def _matches(e: dict, kind: str, key: str) -> bool:
	if kind == "cohort":
		return key.upper() in e["cohorts"] or "ALL" in e["cohorts"]
	if kind == "faculty":
		return key.lower() in [f.lower() for f in e["faculty_ids"]]
	if kind == "room":
		return e["room_id"] == key
	return key.upper() in e["program_ids"]


@frappe.whitelist(methods=["GET"])
def download_ics(plan: str, kind: str, key: str, version: str | None = None):
	"""Every class of a cohort, faculty member, room or programme on its dates (holidays left out), as an .ics file."""
	check_plan(plan)
	if kind not in KINDS or not key:
		frappe.throw(_("Choose a cohort, faculty member, room or programme."))
	version = version or current_version(plan)
	if not version:
		frappe.throw(_("There is no timetable version yet."))
	v = check_version(version)
	if v.plan != plan:
		frappe.throw(_("That version belongs to another semester plan."))
	p = frappe.db.get_value("TT Plan", plan, ["start_date", "end_date", "plan_name"], as_dict=True)
	if not (p.start_date and p.end_date):
		frappe.throw(_("Set the cycle's start and end dates in Semester plan setup first."))
	days = list(plan_week(plan).days)
	holidays = _holidays(plan)
	ranges = _term_ranges(plan, p.start_date, p.end_date)
	slots = sorted(frappe.get_doc("TT Plan", plan).slots, key=lambda r: r.slot_index)
	stamp = now_datetime().strftime("%Y%m%dT%H%M%S")
	lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//APU Timetabling//EN", "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{_ics(p.plan_name)} · {_ics(key)}"]
	for e in entry_dicts(version):
		if not _matches(e, kind, key):
			continue
		first, last = slots[e["slot_index"]], slots[min(len(slots) - 1, e["slot_index"] + int(e["duration"] or 1) - 1)]
		if not (first.start_time and last.end_time):
			continue
		start, end = ranges.get(e["term_id"], ranges["FULL"])
		for d in _teaching_dates(days, holidays, start, end, days[e["day_index"]]):
			t0, t1 = _hhmm(first.start_time).replace(":", ""), _hhmm(last.end_time).replace(":", "")
			lines += [
				"BEGIN:VEVENT", f"UID:{e['name']}-{d:%Y%m%d}@timetable", f"DTSTAMP:{stamp}",
				f"DTSTART:{d:%Y%m%d}T{t0}00", f"DTEND:{d:%Y%m%d}T{t1}00",
				f"SUMMARY:{_ics(e['course_code'])} {_ics(e['course_name'] or '')}".strip(),
				f"LOCATION:{_ics(e['room_name'] or e['room_id'] or '')}", "END:VEVENT",
			]  # fmt: skip
	lines.append("END:VCALENDAR")
	frappe.local.response.filename = f"{frappe.scrub(key)}_timetable.ics"
	frappe.local.response.filecontent = "\r\n".join(lines).encode()
	frappe.local.response.type = "download"


def _ics(text: str) -> str:
	return str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", " ")
