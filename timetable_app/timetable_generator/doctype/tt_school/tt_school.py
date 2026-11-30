# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import clean, ensure_unique_in_campus


class TTSchool(Document):
	def validate(self):
		clean(self, "school_code", "school_name")
		self.school_code = (self.school_code or "").upper()
		self.school_name = self.school_name or self.school_code
		ensure_unique_in_campus(self, "school_code", "School")
