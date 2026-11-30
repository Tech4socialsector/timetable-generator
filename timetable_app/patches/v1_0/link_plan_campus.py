"""TT Plan.campus is now a Link to TT Campus: create a campus record for every campus name plans already use."""

import frappe


def execute():
	used = frappe.get_all("TT Plan", filters={"campus": ("is", "set")}, pluck="campus", distinct=True)
	for name in {(c or "").strip() for c in used} - {""}:
		if not frappe.db.exists("TT Campus", name):
			# system migration step, run by migrate without a session user's permissions
			frappe.get_doc({"doctype": "TT Campus", "campus_name": name}).insert(ignore_permissions=True)
