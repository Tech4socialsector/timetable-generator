"""Change requests: anyone who can see a published timetable asks to move a class; the programme office re-checks
the move against the current timetable and applies or rejects it."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from timetable_app.api.common import build_context, check_plan, check_version, entry_dicts, require_manager
from timetable_app.api.review import _conflicts_for, apply_move
from timetable_app.timetable_generator.utils import plan_week

STATUSES = ("Open", "Applied", "Rejected")


def _target(me: dict, ctx, d, s, room_id):
	d, s = cint(d), cint(s)
	week = ctx.week
	if not (0 <= d < len(week.days) and 0 <= s and s + int(me["duration"] or 1) <= week.slots_per_day):
		frappe.throw(_("The session does not fit in that slot."))
	room = me["room_id"] if room_id is None else (room_id or "")
	if room and room not in ctx.rooms:
		frappe.throw(_("Unknown room {0}.").format(room))
	return d, s, room


def _load(entry: str):
	version = frappe.db.get_value("TT Entry", entry, "version")
	if not version:
		frappe.throw(_("Session not found."), frappe.DoesNotExistError)
	v = check_version(version)
	entries = entry_dicts(version)
	ctx = build_context(v.plan)
	return v, entries, ctx, next(e for e in entries if e["name"] == entry)


@frappe.whitelist(methods=["POST"])
def create_request(entry: str, day_index: int, slot_index: int, reason: str, room_id: str | None = None) -> dict:
	v, entries, ctx, me = _load(entry)
	if frappe.db.get_value("TT Version", v.name, "approval_status") != "Approved":
		frappe.throw(_("Requests are for the published (approved) timetable. Draft versions are changed directly."))
	if not (reason or "").strip():
		frappe.throw(_("Say why the class should move."))
	d, s, room = _target(me, ctx, day_index, slot_index, room_id)
	if (d, s, room) == (me["day_index"], me["slot_index"], me["room_id"]):
		frappe.throw(_("That is where the class already is."))
	if frappe.db.exists("TT Change Request", {"entry": entry, "status": "Open"}):
		frappe.throw(_("There is already an open request for this class."))
	issues = _conflicts_for({**me, "day_index": d, "slot_index": s, "room_id": room}, entries, ctx)
	doc = frappe.get_doc({
		"doctype": "TT Change Request", "plan": v.plan, "version": v.name, "entry": entry,
		"title": f"{me['session_key']} → {ctx.week.days[d]} slot {s}", "status": "Open",
		"from_day": me["day_index"], "from_slot": me["slot_index"], "from_room": me["room_id"],
		"to_day": d, "to_slot": s, "to_room": room, "reason": reason.strip(), "issues": json.dumps(issues),
	}).insert()  # fmt: skip
	return {"name": doc.name, "issues": issues}


@frappe.whitelist(methods=["GET"])
def get_requests(plan: str, status: str = "Open") -> dict:
	check_plan(plan)
	if status not in STATUSES:
		frappe.throw(_("Unknown status {0}.").format(status))
	rows = frappe.get_list(
		"TT Change Request",
		filters={"plan": plan, "status": status},
		fields=["name", "title", "status", "version", "entry", "from_day", "from_slot", "from_room", "to_day", "to_slot", "to_room",
				"reason", "issues", "owner", "creation", "decided_by", "decided_on", "decision_comment"],
		order_by="creation desc",
		limit_page_length=300,
	)  # fmt: skip
	users = {r.owner for r in rows} | {r.decided_by for r in rows if r.decided_by}
	names = dict(frappe.get_all("User", filters={"name": ("in", list(users) or [""])}, fields=["name", "full_name"], as_list=True))
	days = list(plan_week(plan).days)
	for r in rows:
		r["issues"] = json.loads(r.issues or "[]")
		r["requested_by"] = names.get(r.owner) or r.owner
		r["decided_by_name"] = names.get(r.decided_by) or r.decided_by
		r["from_label"] = f"{days[r.from_day]} slot {r.from_slot}{' · ' + r.from_room if r.from_room else ''}" if r.from_day < len(days) else ""
		r["to_label"] = f"{days[r.to_day]} slot {r.to_slot}{' · ' + r.to_room if r.to_room else ''}" if r.to_day < len(days) else ""
	return {"requests": rows, "open": frappe.db.count("TT Change Request", {"plan": plan, "status": "Open"})}


def _open(name: str):
	r = frappe.get_doc("TT Change Request", name)
	check_plan(r.plan, "write")
	require_manager()
	if r.status != "Open":
		frappe.throw(_("This request was already {0}.").format(_(r.status).lower()))
	return r


def _close(r, status: str, comment: str | None):
	r.update({"status": status, "decided_by": frappe.session.user, "decided_on": now_datetime(), "decision_comment": (comment or "").strip() or None})
	r.save()


@frappe.whitelist(methods=["POST"])
def apply_request(name: str, comment: str | None = None, force: int = 0) -> dict:
	"""Re-check the move against the timetable as it is now, then apply it (force: apply despite clashes)."""
	r = _open(name)
	if frappe.db.get_value("TT Plan", r.plan, "active_version") != r.version and frappe.db.get_value("TT Version", r.version, "approval_status") != "Approved":
		frappe.throw(_("This request is for a version that is no longer published."))
	_v, entries, ctx, me = _load(r.entry)
	d, s, room = _target(me, ctx, r.to_day, r.to_slot, r.to_room)
	issues = _conflicts_for({**me, "day_index": d, "slot_index": s, "room_id": room}, entries, ctx)
	if issues and not cint(force):
		return {"applied": False, "issues": issues}
	all_issues = apply_move(r.version, me, d, s, room, ctx, note=" " + _("(change request by {0})").format(r.owner))
	_close(r, "Applied", comment)
	return {"applied": True, "issues": issues, "hard_issues": len(all_issues)}


@frappe.whitelist(methods=["POST"])
def reject_request(name: str, comment: str) -> None:
	r = _open(name)
	if not (comment or "").strip():
		frappe.throw(_("Say why the request is rejected."))
	_close(r, "Rejected", comment)
