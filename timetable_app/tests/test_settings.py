"""Appearance settings (brand colours and font).

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_settings
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class AppearanceSettings(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_defaults_are_apu_brand(self):
		from timetable_app.timetable_generator.doctype.tt_settings.tt_settings import DEFAULTS

		self.assertEqual(DEFAULTS, {"app_name": "Timetabling", "logo": "", "primary_color": "#5A7DFF", "secondary_color": "#F5AB00",
									"font_family": "Merriweather", "heading_font": "Merriweather"})  # fmt: skip

	def test_save_and_session(self):
		from timetable_app.api import session, settings

		a = settings.save_appearance("#7b1fa2", "#1565C0", "Inter", heading_font="Merriweather", app_name="  APU Timetable ", logo="/files/apu.png")
		self.assertEqual(a, {"app_name": "APU Timetable", "logo": "/files/apu.png", "primary_color": "#7B1FA2", "secondary_color": "#1565C0",
							 "font_family": "Inter", "heading_font": "Merriweather"})  # fmt: skip
		self.assertEqual(session.get_session()["appearance"], a)  # every user gets it on page load
		# heading font follows the body font when not given; an empty name falls back to the default
		b = settings.save_appearance("#5A7DFF", "#F5AB00", "Lato", app_name="")
		self.assertEqual((b["heading_font"], b["app_name"], b["logo"]), ("Lato", "Timetabling", ""))
		s = settings.get_settings()
		self.assertTrue(s["can_edit"])
		self.assertIn("Merriweather", s["fonts"])

	def test_rejects_bad_values(self):
		from timetable_app.api import settings

		with self.assertRaises(frappe.ValidationError):
			settings.save_appearance("blue", "#F5AB00", "Merriweather")
		with self.assertRaises(frappe.ValidationError):
			settings.save_appearance("#5A7DFF", "#F5AB00", "Comic Sans MS")
		with self.assertRaises(frappe.ValidationError):
			settings.save_appearance("#5A7DFF", "#F5AB00", "Inter", heading_font="Papyrus")
		with self.assertRaises(frappe.ValidationError):  # every user sees the logo, so it must be public
			settings.save_appearance("#5A7DFF", "#F5AB00", "Inter", logo="/private/files/apu.png")

	def test_only_editors_can_save(self):
		from timetable_app.api import settings

		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			settings.save_appearance("#000000", "#FFFFFF", "Inter")
