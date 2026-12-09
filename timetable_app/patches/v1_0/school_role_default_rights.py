"""PO_RW / PC_RW can change school-tagged records (the school rule in school_scope.py limits them to their schools).

The rights ship in the DocType files. A DocType whose permissions were customised (Roles & permissions screen) ignores
those, so add them to its custom rules too, but only where the role has no rule there yet: a choice an admin made is
kept. Safe to run again.
"""

import frappe
from frappe.core.page.permission_manager import permission_manager as pm

from timetable_app.school_scope import SCOPED_DOCTYPES
from timetable_app.setup import ensure_roles

RIGHTS = ("read", "write", "create", "delete", "report", "export", "print")


def execute():
	ensure_roles()  # after_migrate creates them too, but it runs after patches
	for doctype in SCOPED_DOCTYPES:
		if not frappe.db.exists("Custom DocPerm", {"parent": doctype}):
			continue  # uses the DocType file's rules, which include these
		for role in ("PO_RW", "PC_RW"):
			if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
				continue
			pm.add(doctype, role, 0)
			for ptype in RIGHTS:
				pm.update(doctype, role, 0, ptype, 1)
