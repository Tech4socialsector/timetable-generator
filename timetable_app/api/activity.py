"""Activity & messages: what changed in a cycle, who changed it, and the emails sent about it."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, get_datetime

from timetable_app.api.common import check_plan

RECORDS = {
	"TT Section": ("Course", "course_code"), "TT Faculty": ("Faculty", "faculty_name"), "TT Room": ("Room", "room_id"),
	"TT Category": ("Category", "category_id"), "TT Meeting": ("Meeting", "program_id"), "TT Term": ("Term", "term_id"),
	"TT Programme": ("Programme", "program_id"), "TT Holiday": ("Holiday", "description"), "TT Room Booking": ("Room booking", "title"),
}  # fmt: skip


@frappe.whitelist(methods=["GET"])
def get_activity(plan: str, limit: int = 200) -> dict:
	check_plan(plan)
	limit = max(20, min(cint(limit) or 200, 500))
	items: list[dict] = []
	for dt, (kind, title) in RECORDS.items():
		for r in frappe.get_list(dt, filters={"plan": plan}, fields=["name", title, "creation", "modified", "modified_by"], order_by="modified desc", limit_page_length=limit):
			added = abs((get_datetime(r.modified) - get_datetime(r.creation)).total_seconds()) < 2
			items.append({"at": r.modified, "user": r.modified_by, "kind": kind, "icon": "lucide-plus" if added else "lucide-pencil",
						  "text": _("{0} {1} added").format(kind, r.get(title) or r.name) if added else _("{0} {1} changed").format(kind, r.get(title) or r.name)})  # fmt: skip

	versions = frappe.get_list("TT Version", filters={"plan": plan}, fields=["name", "version_label", "creation", "owner"], limit_page_length=0)
	labels = {v.name: v.version_label or v.name for v in versions}
	for v in versions:
		items.append({"at": v.creation, "user": v.owner, "kind": "Version", "icon": "lucide-layers", "text": _("Version {0} created").format(labels[v.name])})
	if versions:
		for c in frappe.get_all(
			"Comment",
			filters={"reference_doctype": "TT Version", "reference_name": ("in", list(labels)), "comment_type": ("in", ["Info", "Comment"])},
			fields=["reference_name", "content", "creation", "owner"],
			order_by="creation desc",
			limit_page_length=limit,
		):
			items.append({"at": c.creation, "user": c.owner, "kind": "Version", "icon": "lucide-message-square",
						  "text": f"{labels.get(c.reference_name)}: {frappe.utils.strip_html(c.content or '')}"})  # fmt: skip

	for c in frappe.get_list("TT Change", filters={"plan": plan, "status": ("!=", "Pending")}, fields=["title", "status", "checker", "checked_on"], limit_page_length=limit):
		items.append({"at": c.checked_on, "user": c.checker, "kind": "Verification", "icon": "lucide-badge-check", "text": _("Change to {0} {1}").format(c.title, _(c.status).lower())})
	for r in frappe.get_list("TT Change Request", filters={"plan": plan}, fields=["title", "status", "owner", "creation", "decided_by", "decided_on"], limit_page_length=limit):
		items.append({"at": r.creation, "user": r.owner, "kind": "Change request", "icon": "lucide-move", "text": _("Requested {0}").format(r.title)})
		if r.decided_on:
			items.append({"at": r.decided_on, "user": r.decided_by, "kind": "Change request", "icon": "lucide-move", "text": _("Request {0} {1}").format(r.title, _(r.status).lower())})

	items = sorted((i for i in items if i["at"]), key=lambda i: get_datetime(i["at"]), reverse=True)[:limit]
	users = {i["user"] for i in items}
	names = dict(frappe.get_all("User", filters={"name": ("in", list(users) or [""])}, fields=["name", "full_name"], as_list=True))
	for i in items:
		i["user_name"] = names.get(i["user"]) or i["user"]

	refs = [("TT Plan", plan)] + [("TT Version", n) for n in labels]
	messages = frappe.get_all(
		"Communication",
		filters={"communication_type": "Communication", "reference_doctype": ("in", ["TT Plan", "TT Version"]), "reference_name": ("in", [r[1] for r in refs])},
		fields=["subject", "recipients", "sender", "communication_date", "sent_or_received", "delivery_status"],
		order_by="communication_date desc",
		limit_page_length=100,
	)
	return {"items": items, "messages": messages}


# --------------------------------------------------------------------------- audit log (APU workflow: what changed,
# when and by whom, across iterations). Frappe keeps a Version per edit (track_changes) and a Deleted Document per delete.

AUDITED = {**RECORDS, "TT Plan": ("Semester plan", "plan_name")}
SKIP_FIELDS = {"modified", "modified_by", "section_key", "readiness", "readiness_checked_on", "idx"}


def _label(doctype: str, field: str) -> str:
	return frappe.get_meta(doctype).get_label(field) or field


@frappe.whitelist(methods=["GET"])
def get_audit_log(plan: str, limit: int = 1000) -> list[dict]:
	"""Every recorded change to the plan's data: records added, fields changed (before -> after), records deleted."""
	check_plan(plan)
	limit = max(50, min(cint(limit) or 1000, 5000))
	rows: list[dict] = []
	for dt, (kind, title_field) in AUDITED.items():
		filters = {"name": plan} if dt == "TT Plan" else {"plan": plan}
		records = frappe.get_all(dt, filters=filters, fields=["name", title_field, "creation", "owner"], limit_page_length=0)
		titles = {r.name: r.get(title_field) or r.name for r in records}
		if not titles:
			continue
		for r in records:  # Frappe keeps no Version for a new record: its creation says when and by whom
			rows.append({"at": r.creation, "user": r.owner, "kind": kind, "record": titles[r.name], "action": "Added", "changes": []})
		for v in frappe.get_all(
			"Version", filters={"ref_doctype": dt, "docname": ("in", list(titles))},
			fields=["docname", "data", "owner", "creation"], order_by="creation desc", limit_page_length=limit,
		):  # fmt: skip
			data = json.loads(v.data or "{}")
			changes = [
				{"field": _label(dt, f), "before": "" if old is None else str(old), "after": "" if new is None else str(new)}
				for f, old, new in data.get("changed") or []
				if f not in SKIP_FIELDS
			]
			if data.get("created_by") or not changes:
				continue  # creation is listed from the record itself; nothing visible changed
			rows.append({"at": v.creation, "user": v.owner, "kind": kind, "record": titles[v.docname], "action": "Changed", "changes": changes})
	like = f'%"plan": {json.dumps(plan)}%'
	for d in frappe.get_all(
		"Deleted Document", filters={"deleted_doctype": ("in", list(RECORDS)), "data": ("like", like)},
		fields=["deleted_doctype", "deleted_name", "data", "owner", "creation"], order_by="creation desc", limit_page_length=limit,
	):  # fmt: skip
		data = json.loads(d.data or "{}")
		if data.get("plan") != plan:
			continue
		kind, title_field = RECORDS[d.deleted_doctype]
		rows.append({"at": d.creation, "user": d.owner, "kind": kind, "record": data.get(title_field) or d.deleted_name, "action": "Deleted", "changes": []})
	rows.sort(key=lambda r: get_datetime(r["at"]), reverse=True)
	rows = rows[:limit]
	names = dict(frappe.get_all("User", filters={"name": ("in", list({r["user"] for r in rows}) or [""])}, fields=["name", "full_name"], as_list=True))
	for n, r in enumerate(rows):
		r.update(id=n, at=str(r["at"]), user_name=names.get(r["user"]) or r["user"])
	return rows
