"""Campus-wise access: a person limited to a campus sees only that campus's plans and what is inside them.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_campus_access
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class CampusAccess(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		h = frappe.generate_hash(length=6)
		self.a, self.b = f"_TT Campus A {h}", f"_TT Campus B {h}"
		for c in (self.a, self.b):
			frappe.get_doc({"doctype": "TT Campus", "campus_name": c}).insert()
		self.plans = {}
		for key, campus in (("a", self.a), ("b", self.b), ("none", None)):
			p = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {key} {h}", "campus": campus}).insert()
			frappe.get_doc({"doctype": "TT Room", "plan": p.name, "room_id": f"R-{key}", "capacity": 30}).insert()
			self.plans[key] = p.name
		self.user = frappe.get_doc(
			{"doctype": "User", "email": f"campus-{h}@example.com", "first_name": "Campus", "send_welcome_email": 0}
		).insert()
		self.user.add_roles("Timetable Viewer")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _mine(self, doctype, field="name"):
		return set(frappe.get_list(doctype, pluck=field, limit_page_length=0)) & set(self.plans.values())

	def test_unrestricted_user_sees_every_campus(self):
		frappe.set_user(self.user.name)
		self.assertEqual(self._mine("TT Plan"), set(self.plans.values()))
		self.assertEqual(self._mine("TT Room", "plan"), set(self.plans.values()))

	def test_restricted_user_sees_only_their_campus(self):
		from timetable_app.api import roles
		from timetable_app.api.common import check_plan
		from timetable_app.api.session import list_plans

		self.assertEqual(roles.set_user_campuses(self.user.name, [self.a])["campuses"], [self.a])
		frappe.set_user(self.user.name)

		self.assertEqual(self._mine("TT Plan"), {self.plans["a"]})  # strict: the plan without a campus is hidden too
		self.assertEqual(self._mine("TT Room", "plan"), {self.plans["a"]})
		self.assertEqual({p["name"] for p in list_plans()} & set(self.plans.values()), {self.plans["a"]})
		self.assertEqual(set(frappe.get_list("TT Campus", pluck="name", limit_page_length=0)) & {self.a, self.b}, {self.a})

		check_plan(self.plans["a"])
		self.assertRaises(frappe.PermissionError, check_plan, self.plans["b"])
		room_b = frappe.db.get_value("TT Room", {"plan": self.plans["b"]})
		self.assertFalse(frappe.has_permission("TT Room", "read", room_b))

	def test_campuses_listed_changed_and_cleared(self):
		from timetable_app.api import roles

		roles.set_user_campuses(self.user.name, [self.a, self.b])
		row = next(u for u in roles.get_role_users("Timetable Viewer") if u["name"] == self.user.name)
		self.assertEqual(row["campuses"], sorted([self.a, self.b]))

		roles.set_user_campuses(self.user.name, [self.b])
		self.assertEqual(frappe.get_all("User Permission", filters={"user": self.user.name, "allow": "TT Campus"}, pluck="for_value"), [self.b])

		roles.set_user_campuses(self.user.name, [])
		self.assertFalse(frappe.db.exists("User Permission", {"user": self.user.name, "allow": "TT Campus"}))
		self.assertIn(self.a, roles.get_roles()["campuses"])

	def test_unknown_campus_and_non_admin_refused(self):
		from timetable_app.api import roles

		self.assertRaises(frappe.ValidationError, roles.set_user_campuses, self.user.name, ["No Such Campus"])
		frappe.set_user(self.user.name)
		self.assertRaises(frappe.PermissionError, roles.set_user_campuses, self.user.name, [])

	def test_new_staff_user_with_campus(self):
		from timetable_app.api import roles

		email = f"new-{frappe.generate_hash(length=6)}@example.com"
		user = roles.create_staff_user(email, "New", role="Timetable Viewer", send_welcome_email=0, campuses=[self.b])
		self.assertEqual(frappe.db.get_value("User", user, "email"), email)  # the ID may not be the email (newer Frappe)
		self.assertEqual(frappe.get_all("User Permission", filters={"user": user, "allow": "TT Campus"}, pluck="for_value"), [self.b])


if __name__ == "__main__":
	unittest.main()
