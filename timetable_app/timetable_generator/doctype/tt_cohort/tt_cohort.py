# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import clean, ensure_same_campus, ensure_unique_in_campus


class TTCohort(Document):
	def validate(self):
		clean(self, "cohort_id")
		self.cohort_id = (self.cohort_id or "").upper()
		ensure_same_campus(self, "programme", "TT Programme Master")
		ensure_unique_in_campus(self, "cohort_id", "Cohort")
