"""Activity & messages: what changed in a cycle, who changed it, and the emails sent about it."""

from __future__ import annotations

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
