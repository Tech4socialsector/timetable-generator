# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from timetable_app.timetable_generator.utils import plan_week


def assert_in_cycle(plan: str, date) -> None:
	start, end = frappe.db.get_value("TT Plan", plan, ["start_date", "end_date"]) or (None, None)
	if start and end and not getdate(start) <= getdate(date) <= getdate(end):
		frappe.throw(_("The date must be within the cycle ({0} to {1}).").format(frappe.format(start, "Date"), frappe.format(end, "Date")))


class TTRoomBooking(Document):
	def validate(self):
		assert_in_cycle(self.plan, self.booking_date)
		self.title = (self.title or "").strip()
		if not 0 <= (self.slot_index or 0) < plan_week(self.plan).slots_per_day:
			frappe.throw(_("Choose a slot of the cycle's day."))
		if not frappe.db.exists("TT Room", {"plan": self.plan, "room_id": self.room_id}):
			frappe.throw(_("Room {0} is not in this cycle.").format(self.room_id))
		if frappe.db.exists(
			"TT Room Booking",
			{"plan": self.plan, "booking_date": self.booking_date, "slot_index": self.slot_index, "room_id": self.room_id, "name": ("!=", self.name)},
		):
			frappe.throw(_("Room {0} is already booked then.").format(self.room_id), frappe.DuplicateEntryError)
