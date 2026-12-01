# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import (
	DAY_FIELDS,
	assert_plan_editable,
	clean,
	ensure_unique,
	normalise_list,
	validate_availability,
)


class TTFaculty(Document):
	def validate(self):
		assert_plan_editable(self)
		clean(self, "faculty_id", "faculty_name")
		self.faculty_id = (self.faculty_id or "").lower()
		self.faculty_name = self.faculty_name or self.faculty_id
		normalise_list(self, "program_ids", upper=True)
		validate_availability(self)
		ensure_unique(self, "faculty_id", "Faculty")
		self.set_availability_checked()

	def set_availability_checked(self):
		"""Availability counts as checked once a person, not the Course list import, sets it.

		Faculty added automatically from a course (flags.tt_system) start unchecked with every slot free.
		Anyone else who adds a faculty member, or changes a day, has set the availability. The tick can also
		be set by hand for someone who really is free in every slot.
		"""
		if self.flags.tt_system:
			if self.is_new():
				self.availability_checked = 0
			return
		before = self.get_doc_before_save()
		if self.is_new() or (before and any((before.get(d) or "") != (self.get(d) or "") for d in DAY_FIELDS)):
			self.availability_checked = 1
