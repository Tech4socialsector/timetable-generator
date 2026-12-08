"""Install / migrate hooks."""

import frappe

from timetable_app.school_scope import SCHOOL_ROLES

ROLES = {
	"Timetable Super Admin": "Manages schools, Master Data and people's school access on every campus.",
	"Timetable Admin": "Manages schools, Master Data and people's school access on their campuses.",
	"Timetable Manager": "Programme office: sets up data for every school, generates and adjusts timetables.",
	"Timetable Approver": "Reviews and approves timetable versions.",
	"Timetable Viewer": "Can sign in and view terms and timetables, but not change them.",
	# school roles: which schools each holder works on is tagged per person (TT Role School)
	**{role: f"{group} · {access}" for role, (_g, group, access) in SCHOOL_ROLES.items()},
}


def ensure_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def after_install():
	ensure_roles()
	# the installing administrator can use the app straight away
	if frappe.db.exists("User", "Administrator"):
		frappe.get_doc("User", "Administrator").add_roles("Timetable Manager", "Timetable Approver")


def after_migrate():
	ensure_roles()
