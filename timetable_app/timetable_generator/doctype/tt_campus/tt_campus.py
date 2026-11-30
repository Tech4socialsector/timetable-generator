# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import clean


class TTCampus(Document):
	def validate(self):
		clean(self, "campus_name")
