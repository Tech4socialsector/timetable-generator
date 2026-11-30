# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import clean, ensure_same_campus, ensure_unique_in_campus


class TTFacultyMaster(Document):
	def validate(self):
		clean(self, "faculty_id", "faculty_name", "department")
		self.faculty_id = (self.faculty_id or "").lower()
		self.faculty_name = self.faculty_name or self.faculty_id
		ensure_same_campus(self, "school", "TT School")
		ensure_unique_in_campus(self, "faculty_id", "Faculty member")
