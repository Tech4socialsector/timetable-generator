# Copyright (c) 2026, Azim Premji Foundation - TFSS and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document

# Azim Premji University brand colours and the default font
DEFAULTS = {
	"app_name": "Timetabling",
	"logo": "",
	"primary_color": "#5A7DFF",
	"secondary_color": "#F5AB00",
	"font_family": "Merriweather",
	"heading_font": "Merriweather",
}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


class TTSettings(Document):
	def validate(self):
		for f in ("primary_color", "secondary_color"):
			value = (self.get(f) or DEFAULTS[f]).strip()
			if not HEX.match(value):
				frappe.throw(_("{0} must be a colour like #5A7DFF.").format(_(self.meta.get_label(f))))
			self.set(f, value.upper())
		self.font_family = self.font_family or DEFAULTS["font_family"]
		self.heading_font = self.heading_font or DEFAULTS["heading_font"]
		self.app_name = (self.app_name or "").strip() or DEFAULTS["app_name"]
		# shown to every user, so it must be a public file
		if self.logo and not self.logo.startswith("/files/"):
			frappe.throw(_("Upload the logo as a public image."))


def get_appearance() -> dict:
	"""Colours and font for every app user (display values only, so read without a permission check)."""
	values = frappe.db.get_values("TT Settings", "TT Settings", list(DEFAULTS), as_dict=True)
	stored = values[0] if values else {}
	return {k: (stored.get(k) or v) for k, v in DEFAULTS.items()}
