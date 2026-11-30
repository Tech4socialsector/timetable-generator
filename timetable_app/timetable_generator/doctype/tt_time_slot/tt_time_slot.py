# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import to_timedelta

from timetable_app.timetable_generator.utils import clean, ensure_unique_in_campus


class TTTimeSlot(Document):
	def validate(self):
		clean(self, "label")
		if (self.slot_index or 0) < 0:
			frappe.throw(_("Slot number cannot be negative."))
		if self.start_time and self.end_time and to_timedelta(self.end_time) <= to_timedelta(self.start_time):
			frappe.throw(_("A slot must end after it starts."))
		self.label = self.label or f"Slot {self.slot_index}"
		ensure_unique_in_campus(self, "slot_index", "Slot number")
