"""Maker-checker (PO <-> PC verification) and Freeze for a cycle's school data.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_maker_checker
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect


class MakerChecker(unittest.TestCase):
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
		self.S = f"ZM{h}"
		campus = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Campus {h}"}).insert().name
		self.school = frappe.get_doc({"doctype": "TT School", "campus": campus, "school_code": self.S, "school_name": self.S}).insert().name
		frappe.get_doc({"doctype": "TT Room Master", "campus": campus, "room_id": "R1", "room_name": "Room 1", "room_type": "CLASSROOM", "capacity": 60}).insert()
		self.plan = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {h}", "campus": campus}).insert().name
		frappe.get_doc({"doctype": "TT Programme", "plan": self.plan, "program_id": "PA", "school": self.S}).insert()
		self.sec = self._ins("TT Section", course_code="C1", course_name="Old title", school=self.S)
		self.cat = self._ins("TT Category", category_id="CORE", choice_type="NONE")
		frappe.db.set_value("TT Plan", self.plan, "require_verification", 1)  # after the initial upload
		self.po = self._user("po", "PO_RW")
		self.po2 = self._user("po2", "PO_RW")
		self.pc = self._user("pc", "PC_RW")
		self.office = self._user("office", "Timetable Manager")  # programme office

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _user(self, prefix, role):
		u = frappe.get_doc({"doctype": "User", "email": f"{prefix}-{self.S.lower()}@example.com", "first_name": prefix, "send_welcome_email": 0}).insert()
		u.add_roles("Timetable Viewer", role)
		if role in ("PO_RW", "PC_RW"):
			frappe.get_doc({"doctype": "TT Role School", "user": u.name, "role": role, "school": self.school}).insert()
		return u.name

	def _ins(self, doctype, **values):
		values = {"plan": self.plan, **values}
		if doctype == "TT Section":
			values.setdefault("theory_durations", "1")
		# these tests are about the maker-checker rule, not the role permission table
		return frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True).name

	def _save(self, doctype, name, **values):
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		doc.save(ignore_permissions=True)

	def _pending(self):
		return frappe.get_all("TT Change", filters={"plan": self.plan, "status": "Pending"}, fields=["name", "action", "maker_group", "changed_fields", "ref_name"])

	def test_nothing_logged_before_verification_is_on(self):
		frappe.db.set_value("TT Plan", self.plan, "require_verification", 0)
		frappe.set_user(self.po)
		self._save("TT Section", self.sec, course_name="New title")
		self.assertEqual(self._pending(), [])

	def test_po_change_verified_by_pc_only(self):
		from timetable_app.api import changes

		frappe.set_user(self.po)
		self._save("TT Section", self.sec, course_name="New title")
		[c] = self._pending()
		self.assertEqual((c.action, c.maker_group, c.changed_fields), ("Changed", "PO", "course_name"))
		self.assertRaises(frappe.PermissionError, changes.verify, [c.name])  # own change
		frappe.set_user(self.po2)
		self.assertRaises(frappe.PermissionError, changes.verify, [c.name])  # same group
		frappe.set_user(self.office)
		self.assertRaises(frappe.PermissionError, changes.verify, [c.name])  # programme office is the PO side
		frappe.set_user(self.pc)
		data = changes.get_changes(self.plan)
		self.assertEqual(data["waiting_for_me"], 1)
		self.assertEqual(data["changes"][0]["diff"], [{"field": "course_name", "label": "Course Title", "before": "Old title", "after": "New title"}])
		self.assertEqual(changes.verify([c.name]), 1)
		self.assertEqual(frappe.db.get_value("TT Change", c.name, ["status", "checker"]), ("Verified", self.pc))
		self.assertEqual(frappe.db.get_value("TT Section", self.sec, "course_name"), "New title")

	def test_pc_change_verified_by_programme_office(self):
		from timetable_app.api import changes

		frappe.set_user(self.pc)
		self._save("TT Section", self.sec, required_room_capacity=50)
		[c] = self._pending()
		self.assertEqual(c.maker_group, "PC")
		frappe.set_user(self.office)
		changes.verify(c.name)
		self.assertEqual(frappe.db.get_value("TT Change", c.name, "status"), "Verified")

	def test_pending_refs_for_list_tags(self):
		from timetable_app.api import changes

		frappe.set_user(self.po)
		self._save("TT Section", self.sec, course_name="New title")
		self.assertEqual(changes.get_pending_refs(self.plan, "TT Section"), [self.sec])
		for untracked in ("TT Faculty", "TT Room"):  # never verified, so never pending
			self.assertEqual(changes.get_pending_refs(self.plan, untracked), [])

	def test_faculty_availability_needs_no_verification(self):
		fac = frappe.get_doc({"doctype": "TT Faculty", "plan": self.plan, "faculty_id": "f1@example.edu", "program_ids": "PA"}).insert(ignore_permissions=True).name
		frappe.set_user(self.pc)
		self._save("TT Faculty", fac, faculty_name="Changed by PC")
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("TT Change", {"plan": self.plan, "ref_doctype": "TT Faculty"}))

	def test_edits_fold_into_one_change_and_reverting_clears_it(self):
		frappe.set_user(self.po)
		self._save("TT Section", self.sec, course_name="A")
		self._save("TT Section", self.sec, required_room_capacity=30)
		[c] = self._pending()
		self.assertEqual(c.changed_fields, "course_name, required_room_capacity")
		self._save("TT Section", self.sec, course_name="Old title", required_room_capacity=0)
		self.assertEqual(self._pending(), [])

	def test_reject_puts_records_back(self):
		from timetable_app.api import changes

		frappe.set_user(self.po)
		self._save("TT Section", self.sec, course_name="Wrong")
		added = self._ins("TT Section", course_code="C2", school=self.S)
		frappe.delete_doc("TT Category", self.cat, ignore_permissions=True)
		by_ref = {c.ref_name: c.name for c in self._pending()}
		frappe.set_user(self.pc)
		self.assertRaises(frappe.ValidationError, changes.reject, by_ref[self.sec])  # needs a reason
		for ref in (self.sec, added, self.cat):
			changes.reject(by_ref[ref], comment="Not agreed with the school")
		self.assertEqual(frappe.db.get_value("TT Section", self.sec, "course_name"), "Old title")
		self.assertFalse(frappe.db.exists("TT Section", added))
		self.assertEqual(frappe.db.get_value("TT Category", self.cat, "category_id"), "CORE")  # recreated, same name
		self.assertEqual(self._pending(), [])  # the undo is not logged as a new change

	def test_scheduling_type_by_po_needs_no_verification(self):
		frappe.set_user(self.po)
		self._save("TT Category", self.cat, choice_type="GROUPED", choice_count=1)
		self.assertEqual(self._pending(), [])
		frappe.set_user(self.pc)
		self._save("TT Category", self.cat, choice_type="NONE", choice_count=0)
		self.assertEqual(len(self._pending()), 1)

	def test_freeze(self):
		from timetable_app.api import changes, course_plan

		frappe.set_user(self.po)
		self._save("TT Section", self.sec, course_name="New title")
		frappe.set_user("Administrator")
		self.assertRaises(frappe.ValidationError, changes.freeze, self.plan)  # a change is pending
		frappe.set_user(self.pc)
		changes.verify([c.name for c in self._pending()])
		self.assertRaises(frappe.PermissionError, changes.freeze, self.plan)  # programme office only
		frappe.set_user("Administrator")
		changes.freeze(self.plan)
		self.assertRaises(frappe.ValidationError, self._save, "TT Section", self.sec, course_name="Late change")
		self.assertRaises(frappe.ValidationError, course_plan._check_upload, self.plan)
		changes.unfreeze(self.plan)
		self._save("TT Section", self.sec, course_name="Late change")


if __name__ == "__main__":
	unittest.main()
