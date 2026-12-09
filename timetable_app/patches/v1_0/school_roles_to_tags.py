"""Per-school roles (<SCHOOL>_PO_RW, ...) become four roles (PO_RO, PO_RW, PC_RO, PC_RW) plus school tags.

For every old role <CODE>_<PO|PC>_<RO|RW> whose CODE is a Master Data school code:
  - its rights on Timetable DocTypes are added to the matching new role (rights are only ever added),
  - each holder gets the new role and is tagged with every school that has that code (TT Role School),
  - the old role is then removed.
Safe to run again: a second run finds no old roles. Does nothing on a site without them.
"""

import frappe
from frappe.core.page.permission_manager import permission_manager as pm

from timetable_app.school_scope import SCHOOL_ROLES
from timetable_app.setup import ensure_roles

PTYPES = [
	"read",
	"write",
	"create",
	"delete",
	"submit",
	"cancel",
	"amend",
	"report",
	"export",
	"print",
	"email",
	"share",
]


def _old_roles() -> dict[str, tuple[str, str]]:
	"""{old role: (new role, school code)}"""
	codes = {(c or "").strip().upper() for c in frappe.get_all("TT School", pluck="school_code")} - {""}
	out = {}
	for code in codes:
		for new in SCHOOL_ROLES:
			old = f"{code}_{new}"
			if frappe.db.exists("Role", old):
				out[old] = (new, code)
	return out


def _copy_rights(old: str, new: str):
	for row in frappe.get_all(
		"Custom DocPerm", filters={"role": old, "permlevel": 0, "if_owner": 0}, fields=["parent", *PTYPES]
	):
		granted = [p for p in PTYPES if row.get(p)]
		if not granted:
			continue
		if not frappe.db.exists(
			"Custom DocPerm", {"parent": row.parent, "role": new, "permlevel": 0, "if_owner": 0}
		):
			pm.add(row.parent, new, 0)
		for p in granted:
			pm.update(row.parent, new, 0, p, 1)


def execute():
	old_roles = _old_roles()
	if not old_roles:
		return
	ensure_roles()  # after_migrate creates them too, but it runs after patches
	frappe.reload_doc("timetable_generator", "doctype", "tt_role_school")
	for old, (new, code) in old_roles.items():
		_copy_rights(old, new)
		schools = frappe.get_all("TT School", filters={"school_code": code}, pluck="name")
		for user in frappe.get_all(
			"Has Role", filters={"role": old, "parenttype": "User"}, pluck="parent", distinct=True
		):
			doc = frappe.get_doc("User", user)
			doc.add_roles(new)
			for school in schools:
				if not frappe.db.exists("TT Role School", {"user": user, "role": new, "school": school}):
					# system migration step, run by migrate without a session user's permissions
					frappe.get_doc(
						{"doctype": "TT Role School", "user": user, "role": new, "school": school}
					).insert(ignore_permissions=True)
			doc.remove_roles(old)
		for name, parent in frappe.get_all(
			"Custom DocPerm", filters={"role": old}, fields=["name", "parent"], as_list=True
		):
			frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)
			frappe.clear_cache(doctype=parent)
		frappe.delete_doc("Role", old, ignore_permissions=True, force=True)
	extra = [
		r
		for r in (frappe.db.get_single_value("TT Settings", "extra_roles") or "").split("\n")
		if r.strip() and r not in old_roles
	]
	frappe.db.set_single_value("TT Settings", "extra_roles", "\n".join(extra))
