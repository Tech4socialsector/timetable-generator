# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from timetable_app.timetable_generator.utils import clean, ensure_unique_in_campus


class TTRoomMaster(Document):
	def validate(self):
		clean(self, "room_id", "room_name", "building", "lab_type", "layouts")
		self.room_name = self.room_name or self.room_id
		self.capacity = max(0, self.capacity or 0)
		ensure_unique_in_campus(self, "room_id", "Room")
