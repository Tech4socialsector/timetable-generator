"""Timetable Admin (their campuses) and Super Admin (every campus): schools, Master Data and people's school access.

Real users and the real permission table, no ignore_permissions in the test itself.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_admin_roles
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class AdminRoles(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		from timetable_app.api import roles

		frappe.set_user("Administrator")
		h = frappe.generate_hash(length=5)
		self.a = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT A {h}"}).insert().name
		self.b = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT B {h}"}).insert().name
		self.school_a = frappe.get_doc({"doctype": "TT School", "campus": self.a, "school_code": "SA", "school_name": "SA"}).insert().name
		self.school_b = frappe.get_doc({"doctype": "TT School", "campus": self.b, "school_code": "SB", "school_name": "SB"}).insert().name
		self.admin = self._user("admin")
		roles.save_person_access(self.admin, roles=[{"role": "Timetable Admin"}], campuses=[self.a])
		self.super = self._user("super")
		roles.save_person_access(self.super, roles=[{"role": "Timetable Super Admin"}])
		self.person = self._user("person")
		self.elsewhere = self._user("elsewhere")
		roles.save_person_access(self.elsewhere, roles=[{"role": "PC_RW", "schools": [self.school_b]}], campuses=[self.b])

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _user(self, key):
		return frappe.get_doc({"doctype": "User", "email": f"{key}-{frappe.generate_hash(length=6)}@example.com", "first_name": key, "send_welcome_email": 0}).insert().name

	def test_admin_sees_and_grants_only_their_campus(self):
		from timetable_app.api import roles

		frappe.set_user(self.admin)
		data = roles.get_roles()
		self.assertEqual(data["campuses"], [self.a])
		self.assertEqual([s.name for s in data["schools"]], [self.school_a])
		self.assertEqual(set(data["grantable"]), {"PO_RO", "PO_RW", "PC_RO", "PC_RW", "Timetable Viewer"})
		self.assertFalse(data["can_manage_roles"])
		row = roles.save_person_access(self.person, roles=[{"role": "PC_RW", "schools": [self.school_a]}], campuses=[self.a])
		self.assertEqual({r["role"] for r in row["roles"]}, {"PC_RW", "Timetable Viewer"})
		self.assertNotIn(self.elsewhere, [p["name"] for p in roles.get_people()])  # another campus's people

	def test_admin_limits(self):
		from timetable_app.api import roles

		frappe.set_user(self.admin)
		for bad in (
			lambda: roles.save_person_access(self.person, roles=[{"role": "Timetable Manager"}], campuses=[self.a]),  # app role
			lambda: roles.save_person_access(self.person, roles=[{"role": "PC_RW", "schools": [self.school_b]}], campuses=[self.b]),
			lambda: roles.save_person_access(self.person, roles=[{"role": "PC_RW"}], campuses=[]),  # all campuses
			lambda: roles.save_person_access(self.elsewhere, roles=[], campuses=[self.a]),  # someone on another campus
			lambda: roles.get_role_permissions("PC_RW"),  # role rights stay with the System Manager
		):
			with self.assertRaises(frappe.PermissionError):
				bad()

	def test_admin_manages_schools_on_their_campus(self):
		frappe.set_user(self.admin)
		frappe.get_doc({"doctype": "TT School", "campus": self.a, "school_code": "SN", "school_name": "New"}).insert()
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({"doctype": "TT School", "campus": self.b, "school_code": "SN", "school_name": "New"}).insert()
		frappe.get_doc({"doctype": "TT Cohort", "campus": self.a, "cohort_id": "NEW26"}).insert()  # Master Data too

	def test_super_admin_every_campus_but_no_app_roles(self):
		from timetable_app.api import roles

		frappe.set_user(self.super)
		self.assertIsNone(roles.get_roles()["campus_scope"])
		roles.save_person_access(self.person, roles=[{"role": "PO_RW", "schools": [self.school_b]}], campuses=[self.b])
		frappe.get_doc({"doctype": "TT School", "campus": self.b, "school_code": "SX", "school_name": "X"}).insert()
		with self.assertRaises(frappe.PermissionError):
			roles.save_person_access(self.person, roles=[{"role": "Timetable Approver"}])

	def test_admin_creates_a_staff_account_on_their_campus(self):
		from timetable_app.api import roles

		frappe.set_user(self.admin)
		email = f"new-{frappe.generate_hash(length=6)}@example.com"
		with self.assertRaises(frappe.PermissionError):
			roles.create_staff_user(email, "New", send_welcome_email=0)  # needs one of their campuses
		user = roles.create_staff_user(email, "New", send_welcome_email=0, campuses=[self.a])
		self.assertEqual(frappe.get_all("User Permission", filters={"user": user, "allow": "TT Campus"}, pluck="for_value"), [self.a])

	def test_session_flags(self):
		from timetable_app.api.session import get_session

		frappe.set_user(self.admin)
		s = get_session()
		self.assertTrue(s["has_access"] and s["can_manage_access"])
		self.assertFalse(s["can_manage_roles"])


if __name__ == "__main__":
	unittest.main()
