"""Course_Plan and Categories upload: adds and updates, never deletes, fills the rest from Master Data.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_course_plan_upload
"""

import unittest

import frappe

from timetable_app.engine.workbook import INPUT_SHEETS, to_file_sheets, write_workbook
from timetable_app.tests.test_integration import _connect


def _book(sections=(), categories=(), extra_sheet=False) -> bytes:
	sheets = {}
	for name, data in (("Sections", sections), ("Categories", categories)):
		cols = INPUT_SHEETS[name]
		sheets[name] = (cols, [[r.get(c) for c in cols] for r in data])
	if extra_sheet:
		sheets["Rooms"] = (INPUT_SHEETS["Rooms"], [])
	return write_workbook(to_file_sheets(sheets))


def _sec(code, num=1, **kw):
	return {"course_code": code, "section_number": num, "course_name": f"{code} title", "category": "CORE", "theory_durations": "1,1",
			"program_ids": "PA", "school": kw.pop("school", "ZA"), **kw}  # fmt: skip


class CoursePlanUpload(unittest.TestCase):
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
		self.h = h
		self.campus = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Campus {h}"}).insert().name
		school = {}
		for code in ("ZA", "ZB"):
			school[code] = frappe.get_doc({"doctype": "TT School", "campus": self.campus, "school_code": code, "school_name": code}).insert().name
		frappe.get_doc({"doctype": "TT Programme Master", "campus": self.campus, "program_id": "PA", "program_name": "Programme A", "school": school["ZA"]}).insert()
		frappe.get_doc({"doctype": "TT Room Master", "campus": self.campus, "room_id": "R1", "room_name": "Room 1", "room_type": "CLASSROOM", "capacity": 40}).insert()
		frappe.get_doc({"doctype": "TT Faculty Master", "campus": self.campus, "faculty_id": "ann.lee@example.edu", "faculty_name": "Dr Ann Lee", "evening": 1}).insert()
		self.plan = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {h}", "campus": self.campus}).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _file(self, content):
		return frappe.get_doc({"doctype": "File", "file_name": f"cp_{frappe.generate_hash(length=6)}.xlsx", "content": content, "is_private": 1}).insert().file_url

	def _upload(self, content):
		from timetable_app.api import course_plan

		return course_plan.import_upload(self.plan, self._file(content))

	def test_first_upload_adds_and_fills_from_master(self):
		from timetable_app.api import course_plan

		url = self._file(_book([_sec("C1", faculty_id="ann.lee@example.edu"), _sec("C2")], [{"Name": "Core", "ID": "CORE", "choice_type": "NONE"}], extra_sheet=True))
		pv = course_plan.preview(self.plan, url)
		self.assertEqual(pv["counts"]["Course_Plan"], {"add": 2})
		self.assertEqual(pv["counts"]["Categories"], {"add": 1})
		self.assertEqual(pv["ignored_sheets"], ["Rooms"])

		res = course_plan.import_upload(self.plan, url)
		self.assertEqual(res["skipped"], [])
		self.assertEqual(res["counts"]["Course_Plan added"], 2)
		self.assertEqual(res["counts"]["Categories added"], 1)
		self.assertEqual(frappe.db.get_value("TT Programme", {"plan": self.plan, "program_id": "PA"}, ["program_name", "school"]), ("Programme A", "ZA"))
		self.assertTrue(frappe.db.exists("TT Room", {"plan": self.plan, "room_id": "R1", "capacity": 40}))
		fac = frappe.db.get_value("TT Faculty", {"plan": self.plan, "faculty_id": "ann.lee@example.edu"}, ["faculty_name", "evening"])
		self.assertEqual(tuple(fac), ("Dr Ann Lee", 1))

	def test_second_upload_appends_and_updates_without_deleting(self):
		self._upload(_book([_sec("C1", required_room_capacity=30), _sec("C2")], [{"Name": "Core", "ID": "CORE", "choice_type": "NONE"}]))
		# another PO: changes C1's capacity, leaves its title empty, adds C3; C2 is not in the file
		res = self._upload(_book([{**_sec("C1", required_room_capacity=45), "course_name": ""}, _sec("C3")]))
		self.assertEqual(res["counts"]["Course_Plan updated"], 1)
		self.assertEqual(res["counts"]["Course_Plan added"], 1)
		secs = {s.course_code: s for s in frappe.get_all("TT Section", filters={"plan": self.plan}, fields=["course_code", "course_name", "required_room_capacity"])}
		self.assertEqual(sorted(secs), ["C1", "C2", "C3"])  # C2 kept
		self.assertEqual(secs["C1"].required_room_capacity, 45)
		self.assertEqual(secs["C1"].course_name, "C1 title")  # empty cell kept the stored value

		res = self._upload(_book([_sec("C1", required_room_capacity=45)]))
		self.assertEqual(res["counts"], {"Course_Plan unchanged": 1})
		self.assertEqual(frappe.db.count("TT Room", {"plan": self.plan}), 1)  # master rooms not added twice

	def test_bad_rows_are_skipped_not_fatal(self):
		res = self._upload(_book([_sec("C1"), _sec("C1"), _sec("C4", num="x"), {**_sec("C5"), "theory_durations": ""}]))
		self.assertEqual(res["counts"]["Course_Plan added"], 1)
		self.assertEqual(len(res["skipped"]), 3)
		self.assertTrue(any("more than once" in s for s in res["skipped"]))
		self.assertTrue(any("theory or lab" in s for s in res["skipped"]))

	def test_upload_validations_on_combined_data(self):
		from timetable_app.api import course_plan

		self._upload(_book([_sec("C1", category="SHARED")], [{"Name": "Shared", "ID": "SHARED", "choice_type": "NONE"}]))
		url = self._file(_book([_sec("C9", category="SHARED", school="ZB")]))
		rules = {i["code"] for i in course_plan.preview(self.plan, url)["issues"]}
		self.assertIn("category_multi_school", rules)  # existing ZA course + uploaded ZB course share a category

	def test_school_limited_uploader(self):
		from timetable_app.api import course_plan

		for role in ("ZA_PC_RW",):
			if not frappe.db.exists("Role", role):
				frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert()
		user = frappe.get_doc({"doctype": "User", "email": f"po-{self.h.lower()}@example.com", "first_name": "PO", "send_welcome_email": 0}).insert()
		user.add_roles("Timetable Viewer", "ZA_PC_RW")
		from frappe.permissions import add_permission, update_permission_property

		for ptype in ("read", "write", "create"):
			add_permission("TT Section", "ZA_PC_RW")
			update_permission_property("TT Section", "ZA_PC_RW", 0, ptype, 1)
		add_permission("TT Plan", "ZA_PC_RW")
		frappe.set_user(user.name)
		url = self._file(_book([_sec("C1", faculty_id="new.person@example.edu"), _sec("C2", school="ZB")]))
		rows = {r["key"]: r for r in course_plan.preview(self.plan, url)["rows"]}
		self.assertEqual(rows["C2 section 1"]["action"], "error")
		res = course_plan.import_upload(self.plan, url)
		self.assertEqual(res["counts"]["Course_Plan added"], 1)
		self.assertEqual(len(res["skipped"]), 1)
		self.assertIn("ZB", res["skipped"][0])
		self.assertTrue(frappe.db.exists("TT Faculty", {"plan": self.plan, "faculty_id": "new.person@example.edu"}))

	def test_finalised_plan_refused(self):
		frappe.db.set_value("TT Plan", self.plan, "status", "Finalised")
		self.assertRaises(frappe.ValidationError, self._upload, _book([_sec("C1")]))


if __name__ == "__main__":
	unittest.main()
