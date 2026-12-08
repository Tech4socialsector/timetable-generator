"""Fill a semester plan's new Year and Month from its cycle name ("January 2027"); Career defaults to ALL.

Only plans whose Year or Month is empty and whose cycle name reads as "<Month> <Year>". Safe to run again.
"""

import re

import frappe

from timetable_app.api.data_io import MONTHS


def execute():
	for p in frappe.get_all("TT Plan", fields=["name", "academic_year", "plan_year", "plan_month", "career"]):
		values = {}
		m = re.fullmatch(r"\s*([A-Za-z]+)\s+(\d{4})\s*", p.academic_year or "")
		month = next((x for x in MONTHS if m and x.lower().startswith(m.group(1).lower()[:3])), None)
		if m and month and not (p.plan_year and p.plan_month):
			values.update(plan_year=int(m.group(2)), plan_month=month)
		if not p.career:
			values["career"] = "ALL"
		if values:
			frappe.db.set_value("TT Plan", p.name, values, update_modified=False)
