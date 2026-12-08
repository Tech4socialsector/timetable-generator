"""Timetable Admin / Super Admin manage schools and Master Data (APU workflow).

The rights ship in the DocType files. A DocType whose permissions were customised ignores those, so add them to its
custom rules too, only where the role has no rule there yet (an admin's own choice is kept). Safe to run again.
"""

import frappe
from frappe.core.page.permission_manager import permission_manager as pm

from timetable_app.setup import ensure_roles

FULL = ("read", "write", "create", "delete", "report", "export", "print")
READ = ("read", "report", "export", "print")
RIGHTS = {
	**{dt: {"Timetable Super Admin": FULL, "Timetable Admin": FULL}
	   for dt in ("TT School", "TT Programme Master", "TT Cohort", "TT Room Master", "TT Faculty Master", "TT Time Slot")},
	"TT Campus": {"Timetable Super Admin": FULL, "Timetable Admin": READ},
}  # fmt: skip


def execute():
	ensure_roles()  # after_migrate creates them too, but it runs after patches
	for doctype, roles in RIGHTS.items():
		if not frappe.db.exists("Custom DocPerm", {"parent": doctype}):
			continue  # uses the DocType file's rules, which include these
		for role, rights in roles.items():
			if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
				continue
			pm.add(doctype, role, 0)
			for ptype in rights:
				pm.update(doctype, role, 0, ptype, 1)
