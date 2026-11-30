"""App settings: appearance (brand colours and font)."""

from __future__ import annotations

import frappe
from frappe import _

from timetable_app.timetable_generator.doctype.tt_settings.tt_settings import DEFAULTS, get_appearance


@frappe.whitelist(methods=["GET"])
def get_settings() -> dict:
	if not frappe.has_permission("TT Settings", "read"):
		frappe.throw(_("You do not have permission to view the settings."), frappe.PermissionError)
	fonts = [f for f in (frappe.get_meta("TT Settings").get_field("font_family").options or "").split("\n") if f]
	return {"appearance": get_appearance(), "defaults": DEFAULTS, "fonts": fonts, "can_edit": bool(frappe.has_permission("TT Settings", "write"))}


@frappe.whitelist(methods=["POST"])
def save_appearance(
	primary_color: str,
	secondary_color: str,
	font_family: str,
	heading_font: str | None = None,
	app_name: str | None = None,
	logo: str | None = None,
) -> dict:
	if not frappe.has_permission("TT Settings", "write"):
		frappe.throw(_("You do not have permission to change the settings."), frappe.PermissionError)
	doc = frappe.get_single("TT Settings")
	fonts = (doc.meta.get_field("font_family").options or "").split("\n")
	heading_font = heading_font or font_family
	if font_family not in fonts or heading_font not in fonts:
		frappe.throw(_("Choose a font from the list."))
	doc.update({
		"primary_color": primary_color, "secondary_color": secondary_color, "font_family": font_family,
		"heading_font": heading_font, "app_name": (app_name or "")[:60], "logo": logo or "",
	})  # fmt: skip
	doc.save()
	return get_appearance()
