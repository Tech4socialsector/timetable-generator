"""TT Faculty.availability_checked is new: tick it for every existing faculty member whose availability was set.

Left unticked: people added automatically from a course whose availability was never changed (every teaching day
still ALL). Safe to run again: it only ticks records, using the same rule.
"""

import frappe

from timetable_app.timetable_generator.utils import DAY_FIELDS, plan_week

AUTO_REMARK = "Added automatically from course"


def execute():
	rows = frappe.get_all(
		"TT Faculty", filters={"availability_checked": 0}, fields=["name", "plan", "remarks", *DAY_FIELDS]
	)
	for r in rows:
		teaching = [d.lower() for d in plan_week(r.plan).days]
		untouched = (r.remarks or "").startswith(AUTO_REMARK) and all((r.get(d) or "") == "ALL" for d in teaching)
		if not untouched:
			frappe.db.set_value("TT Faculty", r.name, "availability_checked", 1, update_modified=False)
