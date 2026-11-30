# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import clean, ensure_same_campus, ensure_unique_in_campus


class TTProgrammeMaster(Document):
	def validate(self):
		clean(self, "program_id", "program_name")
		self.program_id = (self.program_id or "").upper()
		self.program_name = self.program_name or self.program_id
		ensure_same_campus(self, "school", "TT School")
		ensure_unique_in_campus(self, "program_id", "Programme")
