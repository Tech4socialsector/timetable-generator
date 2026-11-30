# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from timetable_app.timetable_generator.doctype.tt_room_booking.tt_room_booking import assert_in_cycle


class TTHoliday(Document):
	def validate(self):
		assert_in_cycle(self.plan, self.holiday_date)
		self.description = (self.description or "").strip() or _("Holiday")
		if frappe.db.exists("TT Holiday", {"plan": self.plan, "holiday_date": self.holiday_date, "name": ("!=", self.name)}):
			frappe.throw(_("{0} is already a holiday in this cycle.").format(frappe.format(self.holiday_date, "Date")), frappe.DuplicateEntryError)
