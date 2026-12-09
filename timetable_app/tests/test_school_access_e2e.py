"""School-wise access end to end: set on Users & access, enforced by the real role permission table plus the school rule.

No ignore_permissions anywhere: each person works through Frappe's own checks, as the app, Desk and the REST API do.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_school_access_e2e
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class SchoolAccessEndToEnd(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		from timetable_app.api import roles

		frappe.set_user("Administrator")
		h = frappe.generate_hash(length=4).upper()
		self.A, self.B = f"ZA{h}", f"ZB{h}"
		self.campus = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Campus {h}"}).insert().name
		self.other_campus = (
			frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Other {h}"}).insert().name
		)
		self.school = {
			c: frappe.get_doc(
				{"doctype": "TT School", "campus": self.campus, "school_code": c, "school_name": c}
			)
			.insert()
			.name
			for c in (self.A, self.B)
		}
		self.plan = (
			frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {h}", "campus": self.campus})
			.insert()
			.name
		)
		self.other_plan = (
			frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Other {h}", "campus": self.other_campus})
			.insert()
			.name
		)
		self.sec = {c: self._section(f"C{c}", c) for c in (self.A, self.B)}

		def person(key, access):
			email = f"{key}-{h.lower()}@example.com"
			user = frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": key, "send_welcome_email": 0}
			).insert().name  # newer Frappe gives users random IDs, so keep the ID, not the email
			by_role = {}
			for code, role in access.items():
				by_role.setdefault(role, []).append(self.school[code])
			roles.save_person_access(
				user, roles=[{"role": r, "schools": s} for r, s in by_role.items()], campuses=[self.campus]
			)
			return user

		self.editor = person("editor", {self.A: "PC_RW", self.B: "PO_RO"})  # edits A, views B
		self.viewer = person("viewer", {self.A: "PO_RO"})  # views only

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _section(self, code, school):
		return (
			frappe.get_doc(
				{
					"doctype": "TT Section",
					"plan": self.plan,
					"course_code": code,
					"school": school,
					"theory_durations": "1",
				}
			)
			.insert()
			.name
		)

	def test_editor_changes_own_school_only(self):
		frappe.set_user(self.editor)
		self._section("NEW-A", self.A)  # create in their school
		doc = frappe.get_doc("TT Section", self.sec[self.A])
		doc.course_name = "Changed"
		doc.save()
		self.assertRaises(frappe.PermissionError, self._section, "NEW-B", self.B)  # view-only school
		doc = frappe.get_doc("TT Section", self.sec[self.B])
		doc.course_name = "Changed"
		self.assertRaises(frappe.PermissionError, doc.save)
		self.assertRaises(frappe.PermissionError, frappe.delete_doc, "TT Section", self.sec[self.B])
		frappe.delete_doc("TT Section", self.sec[self.A])

	def test_everyone_views_every_school(self):
		for user in (self.editor, self.viewer):
			frappe.set_user(user)
			seen = set(frappe.get_list("TT Section", filters={"plan": self.plan}, pluck="name"))
			self.assertTrue(set(self.sec.values()) <= seen, user)

	def test_view_only_cannot_change(self):
		frappe.set_user(self.viewer)
		self.assertFalse(frappe.has_permission("TT Section", "write"))
		self.assertRaises(frappe.PermissionError, self._section, "NEW-A", self.A)
		doc = frappe.get_doc("TT Section", self.sec[self.A])
		doc.course_name = "Changed"
		self.assertRaises(frappe.PermissionError, doc.save)

	def test_master_data_by_school(self):
		frappe.set_user(self.editor)
		frappe.get_doc(
			{
				"doctype": "TT Programme Master",
				"campus": self.campus,
				"program_id": "MA",
				"school": self.school[self.A],
			}
		).insert()
		self.assertRaises(
			frappe.PermissionError,
			frappe.get_doc(
				{
					"doctype": "TT Programme Master",
					"campus": self.campus,
					"program_id": "MB",
					"school": self.school[self.B],
				}
			).insert,
		)

	def test_campus_limit(self):
		frappe.set_user(self.editor)
		plans = set(frappe.get_list("TT Plan", pluck="name"))
		self.assertIn(self.plan, plans)
		self.assertNotIn(self.other_plan, plans)

	def test_session_tells_the_app(self):
		from timetable_app.api.session import get_session

		frappe.set_user(self.editor)
		s = get_session()
		self.assertEqual(s["school_access"], {"view": sorted([self.A, self.B]), "edit": [self.A]})
		self.assertIn("TT Section", s["write_doctypes"])
		self.assertFalse(s["can_manage_access"])
		frappe.set_user(self.viewer)
		s = get_session()
		self.assertEqual(s["school_access"], {"view": [self.A], "edit": []})
		self.assertNotIn("TT Section", s["write_doctypes"])

	def test_api_accepts_email_or_id(self):
		from timetable_app.api import roles

		email = frappe.db.get_value("User", self.viewer, "email")
		row = roles.save_person_access(email, roles=[{"role": "PO_RW", "schools": [self.school[self.A]]}])
		self.assertEqual((row["name"], row["email"]), (self.viewer, email))
		self.assertIn("PO_RW", frappe.get_roles(self.viewer))

	def test_one_level_per_school(self):
		from timetable_app.api import roles

		with self.assertRaises(frappe.ValidationError):
			roles.save_person_access(
				self.viewer,
				roles=[
					{"role": "PO_RW", "schools": [self.school[self.A]]},
					{"role": "PC_RO", "schools": [self.school[self.A]]},
				],
			)

	def test_no_access_after_removal(self):
		from timetable_app.api import roles

		roles.save_person_access(self.editor, roles=[], campuses=[])
		self.assertFalse(set(frappe.get_roles(self.editor)) & {"PC_RW", "PO_RO", "Timetable Viewer"})
		self.assertFalse(frappe.db.exists("TT Role School", {"user": self.editor}))


if __name__ == "__main__":
	unittest.main()
