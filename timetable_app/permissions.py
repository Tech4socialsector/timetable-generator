"""Campus-wise access.

A User Permission "Allow: TT Campus = <campus>" limits a person to that campus. Frappe applies it on its own to
every DocType that links to TT Campus (master data and TT Plan). The hooks below make it strict for plans (a plan
with no campus is hidden from restricted people) and carry it to everything inside a plan, which links to TT Plan
rather than TT Campus. People without a campus restriction are not affected.
"""

import frappe

PLAN_CHILD_DOCTYPES = (
	"TT Category", "TT Change", "TT Change Request", "TT Entry", "TT Holiday", "TT Room Booking", "TT Faculty", "TT Meeting", "TT Programme", "TT Room", "TT Section", "TT Term", "TT Version",
)  # fmt: skip


def allowed_campuses(user: str | None = None) -> list[str] | None:
	"""Campuses the user is limited to, or None when they are not limited."""
	user = user or frappe.session.user
	if user == "Administrator":
		return None
	rows = frappe.permissions.get_user_permissions(user).get("TT Campus")
	if not rows:
		return None
	return sorted({r.get("doc") for r in rows if r.get("doc")})


def _in_list(values: list[str]) -> str:
	return ", ".join(frappe.db.escape(v) for v in values) or "''"


def plan_query_conditions(user: str | None = None, doctype: str | None = None) -> str:
	campuses = allowed_campuses(user)
	if campuses is None:
		return ""
	return f"`tabTT Plan`.`campus` in ({_in_list(campuses)})"


def plan_child_query_conditions(user: str | None = None, doctype: str | None = None) -> str:
	campuses = allowed_campuses(user)
	if campuses is None or not doctype:
		return ""
	return (
		f"`tab{doctype}`.`plan` in (select `name` from `tabTT Plan` where `campus` in ({_in_list(campuses)}))"
	)


def has_plan_permission(doc, ptype: str | None = None, user: str | None = None, debug: bool = False) -> bool:
	campuses = allowed_campuses(user)
	return True if campuses is None else (doc.get("campus") in campuses)


def has_plan_child_permission(
	doc, ptype: str | None = None, user: str | None = None, debug: bool = False
) -> bool:
	campuses = allowed_campuses(user)
	if campuses is None or not doc.get("plan"):
		return True
	return frappe.db.get_value("TT Plan", doc.plan, "campus") in campuses
