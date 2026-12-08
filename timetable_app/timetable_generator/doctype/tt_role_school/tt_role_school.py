# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from timetable_app.school_scope import SCHOOL_ROLES


class TTRoleSchool(Document):
	def validate(self):
		if self.role not in SCHOOL_ROLES:
			frappe.throw(_("Schools can only be tagged to {0}.").format(", ".join(SCHOOL_ROLES)))
		if frappe.db.exists(
			"TT Role School",
			{"user": self.user, "role": self.role, "school": self.school, "name": ("!=", self.name)},
		):
			frappe.throw(_("{0} is already tagged to this school for {1}.").format(self.user, self.role))
