"""Timetable checks (issues, day x slot heatmap, unplaced sessions) and What-if (try moves without saving)."""

from __future__ import annotations

from collections import Counter

import frappe
from frappe import _
from frappe.utils import cint, get_datetime

from timetable_app.api.common import build_context, check_plan, check_version, entry_dicts, loads
from timetable_app.engine.checks import check_entries, occupied
from timetable_app.engine.scenario_builder import split_list


def current_version(plan: str) -> str | None:
	"""The plan's published version, else its latest completed one."""
	active = frappe.db.get_value("TT Plan", plan, "active_version")
	if active:
		return active
	rows = frappe.get_list(
		"TT Version", filters={"plan": plan, "run_status": "Completed"}, pluck="name", order_by="creation desc", limit_page_length=1
	)
	return rows[0] if rows else None


@frappe.whitelist(methods=["GET"])
def get_versions(plan: str) -> dict:
	"""Completed versions to choose from, newest first, and the one to show by default."""
	check_plan(plan)
	rows = frappe.get_list(
		"TT Version",
		filters={"plan": plan, "run_status": "Completed"},
		fields=["name", "version_label", "approval_status", "hard_issues", "soft_issues", "creation"],
		order_by="creation desc",
		limit_page_length=100,
	)
	return {"versions": rows, "default": current_version(plan)}


@frappe.whitelist(methods=["GET"])
def get_checks(version: str) -> dict:
	v = check_version(version)
	doc = frappe.get_doc("TT Version", version)
	entries = entry_dicts(version)
	ctx = build_context(v.plan)
	week = ctx.week
	spd = week.slots_per_day
	hard = loads(doc.checks, []) or []
	soft = loads(doc.violations, []) or []

	where = {e["name"]: occupied(e, spd) for e in entries}
	sessions = Counter(sl for slots in where.values() for sl in slots)
	clashes: Counter = Counter()
	for i in hard:
		for sl in {sl for name in i.get("entries", []) for sl in where.get(name, [])}:
			clashes[sl] += 1
	heat = [
		[{"sessions": sessions.get(d * spd + s, 0), "clashes": clashes.get(d * spd + s, 0)} for s in range(spd)]
		for d in range(len(week.days))
	]

	# the day x slot cells each issue covers, for the heatmap filter
	by_key = {e["session_key"]: e["name"] for e in entries}
	for i in [*hard, *soft]:
		cells = {sl for name in i.get("entries", []) for sl in where.get(name, [])}
		if i.get("session_key") in by_key:
			cells |= set(where.get(by_key[i["session_key"]], []))
		if i.get("day_index") is not None and i.get("slot_index") is not None:
			cells.add(i["day_index"] * spd + i["slot_index"])
		i["cells"] = sorted(cells)

	placed = Counter(e["section_key"] for e in entries)
	made = get_datetime(doc.creation)
	unplaced = []
	for sec in frappe.get_all(
		"TT Section",
		filters={"plan": v.plan},
		fields=["section_key", "course_code", "section_number", "course_name", "theory_durations", "lab_durations", "creation"],
		limit_page_length=0,
	):
		expected = len(split_list(sec.theory_durations or "")) + len(split_list(sec.lab_durations or ""))
		missing = expected - placed.get(sec.section_key, 0)
		if missing > 0:
			unplaced.append({
				"section_key": sec.section_key, "course_code": sec.course_code, "section_number": sec.section_number,
				"course_name": sec.course_name, "expected": expected, "missing": missing,
				"reason": _("Added to the Course Plan after this version was made; generate again to place it.")
				if get_datetime(sec.creation) > made else _("Not in this version (an imported timetable, or the course's sessions changed)."),
			})  # fmt: skip

	def by_rule(items):
		c = Counter(i.get("rule") for i in items)
		return [{"rule": r, "count": n} for r, n in c.most_common()]

	return {
		"version": {k: doc.get(k) for k in ("name", "version_label", "approval_status", "hard_issues", "soft_issues", "source")},
		"week": {"days": list(week.days), "slots_per_day": spd},
		"slots": [{"slot_index": s.slot_index, "label": s.label} for s in frappe.get_doc("TT Plan", v.plan).slots],
		"hard": hard,
		"soft": soft,
		"hard_by_rule": by_rule(hard),
		"soft_by_rule": by_rule(soft),
		"heat": heat,
		"sessions": len(entries),
		"unplaced": sorted(unplaced, key=lambda u: u["course_code"]),
	}


@frappe.whitelist(methods=["POST"])
def simulate(version: str, moves: list[dict] | str) -> dict:
	"""Clashes before and after moving sessions, without saving anything."""
	v = check_version(version)
	if isinstance(moves, str):
		moves = frappe.parse_json(moves)
	if not moves or len(moves) > 50:
		frappe.throw(_("Try 1 to 50 moves at a time."))
	entries = entry_dicts(version)
	ctx = build_context(v.plan)
	week = ctx.week
	by_name = {e["name"]: e for e in entries}
	after = [dict(e) for e in entries]
	after_by_name = {e["name"]: e for e in after}
	described = []
	for m in moves:
		e = after_by_name.get(m.get("entry"))
		if not e:
			frappe.throw(_("Session {0} is not in this version.").format(m.get("entry")))
		d, s = cint(m.get("day_index")), cint(m.get("slot_index"))
		if not (0 <= d < len(week.days) and 0 <= s and s + int(e["duration"] or 1) <= week.slots_per_day):
			frappe.throw(_("{0} does not fit in that slot.").format(e["session_key"]))
		room = e["room_id"] if m.get("room_id") is None else (m.get("room_id") or "")
		if room and room not in ctx.rooms:
			frappe.throw(_("Unknown room {0}.").format(room))
		e.update(day_index=d, slot_index=s, room_id=room)
		old = by_name[e["name"]]
		described.append({
			"entry": e["name"], "session_key": e["session_key"], "course_name": e["course_name"],
			"from": f"{week.days[old['day_index']]} slot {old['slot_index']}{' · ' + old['room_id'] if old['room_id'] else ''}",
			"to": f"{week.days[d]} slot {s}{' · ' + room if room else ''}",
		})  # fmt: skip
	before_issues = check_entries(entries, ctx)
	after_issues = check_entries(after, ctx)

	def key(i):
		return (i.get("rule"), i.get("message"))

	b, a = {key(i) for i in before_issues}, {key(i) for i in after_issues}
	return {
		"before": len(before_issues),
		"after": len(after_issues),
		"new": [i for i in after_issues if key(i) not in b],
		"resolved": [i for i in before_issues if key(i) not in a],
		"moves": described,
	}


@frappe.whitelist(methods=["POST"])
def try_absence(version: str, kind: str, key: str, day_index: int | None = None, slot_index: int | None = None) -> dict:
	"""Which classes a faculty member's absence or a room closure would hit, and where they could go. Saves nothing.

	kind "faculty": the person is away (a whole day, or one slot of it); each hit class gets its clash-free start
	slots outside the absence, keeping its room. kind "room": the room is closed (the whole week, a day, or one
	slot); each hit class gets the suitable rooms free at the same time.
	"""
	from timetable_app.api.review import _conflicts_for, _room_suits

	v = check_version(version)
	if kind not in ("faculty", "room") or not key:
		frappe.throw(_("Choose a faculty member or a room."))
	entries = entry_dicts(version)
	ctx = build_context(v.plan)
	week = ctx.week
	spd = week.slots_per_day
	if day_index in (None, ""):
		if kind == "faculty":
			frappe.throw(_("Choose the day the faculty member is away."))
		blocked = set(range(week.total))
	else:
		d = cint(day_index)
		if not 0 <= d < len(week.days):
			frappe.throw(_("Choose a day of the cycle's week."))
		blocked = {d * spd + cint(slot_index)} if slot_index not in (None, "") else set(range(d * spd, (d + 1) * spd))
	key = key.lower() if kind == "faculty" else key
	if kind == "room" and key not in ctx.rooms:
		frappe.throw(_("Unknown room {0}.").format(key))

	def hit(e):
		mine = key in [f.lower() for f in e["faculty_ids"]] if kind == "faculty" else e["room_id"] == key
		return mine and bool(set(occupied(e, spd)) & blocked)

	def where(e):
		return f"{week.days[e['day_index']]} slot {e['slot_index']}{' · ' + e['room_id'] if e['room_id'] else ''}"

	affected = []
	for e in (e for e in entries if hit(e)):
		item = {"entry": e["name"], "session_key": e["session_key"], "course_name": e["course_name"], "where": where(e), "options": []}
		if kind == "faculty":
			for start in range(week.total):
				d, s = week.split(start)
				if s + int(e["duration"] or 1) > spd:
					continue
				cand = {**e, "day_index": d, "slot_index": s}
				if set(occupied(cand, spd)) & blocked or (d, s) == (e["day_index"], e["slot_index"]):
					continue
				if not _conflicts_for(cand, entries, ctx):
					item["options"].append(f"{week.days[d]} slot {s}")
		else:
			span = set(occupied(e, spd))
			busy = {o["room_id"] for o in entries if o["name"] != e["name"] and o["room_id"] and span & set(occupied(o, spd)) and ctx.resources_clash(e["term_id"], o["term_id"])}
			item["options"] = sorted(
				rid for rid, r in ctx.rooms.items() if rid != key and rid not in busy and span <= r["slots"] and _room_suits(e, r, ctx)
			)
		affected.append(item)
	return {"affected": affected, "kind": kind}
