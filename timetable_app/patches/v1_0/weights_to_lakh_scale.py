"""Preference weights move from a scale of 100 to 1,00,000 (100 -> 1,00,000; 200 -> 2,00,000), so the penalties stay
the same and weights can be set more finely. Plans whose weights are all at most 1,000 are on the old scale. Generated
versions keep their recorded weights; the scheduler reads old ones on the old scale (no "weight_scale" key).
"""

import frappe

from timetable_app.engine.runner import OLD_WEIGHT_SCALE, WEIGHT_SCALE
from timetable_app.timetable_generator.doctype.tt_plan.tt_plan import WEIGHT_FIELDS


def execute():
	factor = WEIGHT_SCALE // OLD_WEIGHT_SCALE
	for p in frappe.get_all("TT Plan", fields=["name", *WEIGHT_FIELDS]):
		values = [p.get(f) or 0 for f in WEIGHT_FIELDS]
		if max(values) > 10 * OLD_WEIGHT_SCALE:
			continue  # already on the new scale
		frappe.db.set_value("TT Plan", p.name, {f: (p.get(f) or 0) * factor for f in WEIGHT_FIELDS}, update_modified=False)
