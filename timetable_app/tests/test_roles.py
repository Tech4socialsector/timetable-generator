"""Roles & Permissions: which roles are listed, rights with their dependencies, members, staff users, removal.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_roles
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class RolesAndPermissions(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		self.code = f"ZT{frappe.generate_hash(length=4).upper()}"
		campus = f"_TT Campus {frappe.generate_hash(length=6)}"
		frappe.get_doc({"doctype": "TT Campus", "campus_name": campus}).insert()
		frappe.get_doc({"doctype": "TT School", "campus": campus, "school_code": self.code, "school_name": "Test School"}).insert()
		self.user = self._user(f"{self.code.lower()}@example.com")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_cache(doctype="TT Room")

	def _user(self, email):
		return frappe.get_doc({"doctype": "User", "email": email, "first_name": "Test", "send_welcome_email": 0}).insert().name

	def rights(self, role, doctype="TT Room"):
		from timetable_app.api import roles

		return next(d for d in roles.get_role_permissions(role) if d["doctype"] == doctype)

	def test_roles_listed(self):
		from timetable_app.api import roles

		data = roles.get_roles()
		self.assertEqual(len([r for r in data["missing_school_roles"] if r.startswith(self.code)]), 4)
		self.assertEqual(roles.create_school_roles() >= 4, True)
		listed = {r["role"]: r for r in roles.get_roles()["roles"]}
		self.assertTrue(listed["Timetable Manager"]["locked"])
		self.assertEqual(listed[f"{self.code}_PC_RW"]["kind"], "school")
		self.assertEqual(listed[f"{self.code}_PC_RW"]["description"], "Programme Coordinator · Read-write")
		self.assertNotIn("System Manager", listed)  # never edited here

	def test_rights_follow_their_dependencies(self):
		from timetable_app.api import roles

		role = roles.create_role(f"ZT Tester {self.code}")
		self.assertEqual(self.rights(role)["rights"]["read"], 0)
		r = roles.set_permission(role, "TT Room", "create", 1)  # create needs read and write
		self.assertEqual((r["read"], r["write"], r["create"], r["delete"]), (1, 1, 1, 0))
		self.assertTrue(self.rights(role)["customised"])
		r = roles.set_permission(role, "TT Room", "read", 0)  # everything needs read
		self.assertEqual((r["read"], r["write"], r["create"]), (0, 0, 0))
		with self.assertRaises(frappe.ValidationError):  # TT Room is not submittable
			roles.set_permission(role, "TT Room", "submit", 1)
		with self.assertRaises(frappe.ValidationError):
			roles.set_permission(role, "User", "read", 1)  # not a Timetable DocType

	def test_turn_off_standard_right_and_reset(self):
		from timetable_app.api import roles

		self.assertEqual(self.rights("Timetable Viewer")["rights"]["read"], 1)  # shipped in the DocType
		roles.set_permission("Timetable Viewer", "TT Room", "read", 0)
		self.assertEqual(self.rights("Timetable Viewer")["rights"]["read"], 0)
		self.assertEqual(self.rights("Timetable Manager")["rights"]["write"], 1)  # other roles keep theirs
		roles.reset_doctype("TT Room")
		r = self.rights("Timetable Viewer")
		self.assertEqual((r["rights"]["read"], r["customised"]), (1, False))

	def test_members_and_staff_users(self):
		from timetable_app.api import roles

		roles.create_school_roles()
		role = f"{self.code}_PO_RW"
		roles.add_member(role, self.user)
		self.assertTrue({role, "Timetable Viewer"} <= set(frappe.get_roles(self.user)))  # school roles also get Viewer
		self.assertEqual([u.name for u in roles.get_role_users(role)], [self.user])
		roles.remove_member(role, self.user)
		self.assertNotIn(role, frappe.get_roles(self.user))
		with self.assertRaises(frappe.ValidationError):
			roles.add_member("System Manager", self.user)

		new = roles.create_staff_user(f"new.{self.code.lower()}@example.com", "New", role=role, send_welcome_email=0)
		self.assertIn(role, frappe.get_roles(new))
		with self.assertRaises(frappe.ValidationError):
			roles.create_staff_user(new, "Again")

	def test_remove_role(self):
		from timetable_app.api import roles

		role = roles.create_role(f"ZT Remove {self.code}")
		roles.set_permission(role, "TT Room", "read", 1)
		roles.add_member(role, self.user)
		with self.assertRaises(frappe.ValidationError):  # still held by someone
			roles.delete_role(role)
		roles.remove_member(role, self.user)
		roles.delete_role(role)
		self.assertFalse(frappe.db.exists("Role", role))
		self.assertFalse(frappe.db.exists("Custom DocPerm", {"role": role}))
		with self.assertRaises(frappe.ValidationError):
			roles.delete_role("Timetable Viewer")  # comes with the app

	def test_only_system_manager(self):
		from timetable_app.api import roles

		manager = frappe.get_doc("User", self._user(f"m{self.code.lower()}@example.com"))
		manager.add_roles("Timetable Manager")
		frappe.set_user(manager.name)
		for call in (roles.get_roles, lambda: roles.set_permission("Timetable Viewer", "TT Room", "read", 0),
					 lambda: roles.create_role("X"), lambda: roles.reset_doctype("TT Room"), lambda: roles.search_users("a")):  # fmt: skip
			with self.assertRaises(frappe.PermissionError):
				call()
