"""School-scoped editing: school-role holders view every school but change only the schools tagged to their _RW roles.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_school_scope
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class SchoolScope(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		h = frappe.generate_hash(length=4).upper()
		self.A, self.B = f"ZA{h}", f"ZB{h}"
		self.campus = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Campus {h}"}).insert().name
		self.school = {}
		for code in (self.A, self.B):
			self.school[code] = frappe.get_doc({"doctype": "TT School", "campus": self.campus, "school_code": code, "school_name": code}).insert().name
		self.plan = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {h}", "campus": self.campus}).insert().name
		for code in (self.A, self.B):
			self._ins("TT Programme", program_id=f"P{code}", school=code)
		self.sec = {code: self._ins("TT Section", course_code=f"C{code}", school=code, category=f"CAT{code}") for code in (self.A, self.B)}
		self.user = frappe.get_doc({"doctype": "User", "email": f"school-{h.lower()}@example.com", "first_name": "School", "send_welcome_email": 0}).insert()
		self.user.add_roles("Timetable Viewer", "PC_RW", "PO_RO")
		self._tag("PC_RW", self.A)
		self._tag("PO_RO", self.B)

	def _tag(self, role, code):
		frappe.get_doc({"doctype": "TT Role School", "user": self.user.name, "role": role, "school": self.school[code]}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _ins(self, doctype, **values):
		values = {"plan": self.plan, **values}
		if doctype == "TT Section":
			values.setdefault("theory_durations", "1")
		if doctype == "TT Meeting":
			values.setdefault("meeting_slots", "0")
		# ignore_permissions: these tests are about the school rule (doc_events), not the role permission table
		return frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True).name

	def _save(self, doctype, name, **values):
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		doc.save(ignore_permissions=True)

	def as_user(self):
		frappe.set_user(self.user.name)

	def test_who_is_limited(self):
		from timetable_app.school_scope import school_access

		self.assertIsNone(school_access())  # Administrator
		self.assertEqual(school_access(self.user.name), {"view": [self.A, self.B], "edit": [self.A]})
		self.user.add_roles("Timetable Manager")  # programme office edits every school
		self.assertIsNone(school_access(self.user.name))

	def test_untagged_school_role_is_view_only(self):
		from timetable_app.school_scope import school_access

		frappe.db.delete("TT Role School", {"user": self.user.name})
		self.assertEqual(school_access(self.user.name), {"view": [], "edit": []})
		self.as_user()
		self.assertRaises(frappe.PermissionError, self._save, "TT Section", self.sec[self.A], course_name="Changed")

	def test_sections_of_own_school_only(self):
		self.as_user()
		self._ins("TT Section", course_code="NEWA", school=self.A)
		self._save("TT Section", self.sec[self.A], course_name="Changed")
		self.assertRaises(frappe.PermissionError, self._ins, "TT Section", course_code="NEWB", school=self.B)
		self.assertRaises(frappe.PermissionError, self._ins, "TT Section", course_code="NOSCHOOL")
		self.assertRaises(frappe.PermissionError, self._save, "TT Section", self.sec[self.B], course_name="Changed")
		self.assertRaises(frappe.PermissionError, self._save, "TT Section", self.sec[self.A], school=self.B)  # moving it away
		self.assertRaises(frappe.PermissionError, frappe.delete_doc, "TT Section", self.sec[self.B], ignore_permissions=True)
		frappe.delete_doc("TT Section", self.sec[self.A], ignore_permissions=True)

	def test_message_names_the_schools(self):
		self.as_user()
		with self.assertRaises(frappe.PermissionError) as e:
			self._save("TT Section", self.sec[self.B], course_name="Changed")
		self.assertIn(self.B, str(e.exception))
		self.assertIn(self.A, str(e.exception))

	def test_categories_meetings_faculty(self):
		cat_b = self._ins("TT Category", category_id=f"CAT{self.B}")
		self.as_user()
		self.assertRaises(frappe.PermissionError, self._save, "TT Category", cat_b, category_name="x")
		self._ins("TT Category", category_id="UNUSED")  # no course uses it yet
		self._ins("TT Meeting", program_id=f"P{self.A}")
		self.assertRaises(frappe.PermissionError, self._ins, "TT Meeting", program_id=f"P{self.B}")
		self._ins("TT Faculty", faculty_id="F1", program_ids=f"P{self.A}, P{self.B}")  # teaches in both: allowed
		self.assertRaises(frappe.PermissionError, self._ins, "TT Faculty", faculty_id="F2", program_ids=f"P{self.B}")

	def test_master_data_by_school(self):
		self.as_user()
		frappe.get_doc({"doctype": "TT Programme Master", "campus": self.campus, "program_id": "MA", "school": self.school[self.A]}).insert(ignore_permissions=True)
		self.assertRaises(
			frappe.PermissionError,
			frappe.get_doc({"doctype": "TT Programme Master", "campus": self.campus, "program_id": "MB", "school": self.school[self.B]}).insert,
			ignore_permissions=True,
		)

	def test_read_only_school_role_cannot_change(self):
		frappe.get_doc("User", self.user.name).remove_roles("PC_RW")
		self._tag("PO_RO", self.A)
		self.as_user()
		self.assertRaises(frappe.PermissionError, self._save, "TT Section", self.sec[self.A], course_name="Changed")

	def test_programme_office_unchanged(self):
		self._save("TT Section", self.sec[self.B], course_name="Changed by admin")
		self._ins("TT Section", course_code="NOSCHOOL")

	def test_session_reports_access(self):
		from timetable_app.api.session import get_session

		self.as_user()
		s = get_session()
		self.assertEqual(s["school_access"], {"view": [self.A, self.B], "edit": [self.A]})
		self.assertIsInstance(s["write_doctypes"], list)


if __name__ == "__main__":
	unittest.main()
