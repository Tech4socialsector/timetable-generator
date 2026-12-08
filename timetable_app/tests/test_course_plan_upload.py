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

	def test_categories_populate_from_the_course_plan(self):
		from timetable_app.api.common import plan_rows
		from timetable_app.api.master_checks import generation_checks

		res = self._upload(_book([_sec("C1", category="NEWCAT")]))
		self.assertEqual(res["counts"].get("Categories added from courses"), 1)
		cat = frappe.db.get_value("TT Category", {"plan": self.plan, "category_id": "NEWCAT"}, ["category_name", "choice_type"], as_dict=True)
		self.assertEqual((cat.category_name, cat.choice_type or ""), ("NEWCAT", ""))
		codes = {i["code"] for i in generation_checks(plan_rows(self.plan)) if i["ref"] == "NEWCAT"}
		self.assertEqual(codes, {"scheduling_type_missing"})  # the PO must set it before generating
		self.assertEqual(self._upload(_book([_sec("C2", category="NEWCAT")]))["counts"].get("Categories added from courses"), None)

	def test_first_upload_rows_are_verified_by_the_pc(self):
		from timetable_app.api import changes, roles

		za = frappe.db.get_value("TT School", {"campus": self.campus, "school_code": "ZA"})
		people = {}
		for role in ("PO_RW", "PC_RW"):
			email = f"{role.lower()}-{self.h.lower()}@example.com"
			people[role] = frappe.get_doc({"doctype": "User", "email": email, "first_name": role, "send_welcome_email": 0}).insert().name
			roles.save_person_access(people[role], roles=[{"role": role, "schools": [za]}])
		self.assertFalse(frappe.db.get_value("TT Plan", self.plan, "require_verification"))  # verification not on yet
		frappe.set_user(people["PO_RW"])
		self._upload(_book([_sec("C1"), _sec("C2")]))
		pending = frappe.get_all("TT Change", filters={"plan": self.plan, "status": "Pending"}, fields=["name", "action", "maker_group", "schools"])
		self.assertEqual(sorted((c.action, c.maker_group, c.schools) for c in pending), [("Added", "PO", "ZA")] * 2)
		self.assertFalse(any(c["can_check"] for c in changes.get_changes(self.plan)["changes"]))  # not their own rows
		frappe.set_user(people["PC_RW"])
		self.assertEqual(changes.verify([c.name for c in pending]), 2)  # the school's PC verifies them together
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("TT Change", {"plan": self.plan, "status": "Pending"}))

	def test_si_no_is_kept_and_never_changes(self):
		def book(rows):
			cols = INPUT_SHEETS["Sections"]
			return write_workbook(to_file_sheets({"Sections": (cols, [[r.get(c) for c in cols] for r in rows])}))

		def si(code):
			return frappe.db.get_value("TT Section", {"plan": self.plan, "course_code": code}, "serial_no") or None

		self._upload(book([{**_sec("C1"), "SI no": "7"}, _sec("C2")]))
		self.assertEqual((si("C1"), si("C2")), ("7", None))  # stored on add
		self._upload(book([{**_sec("C1"), "SI no": "99"}, {**_sec("C2"), "SI no": "8"}]))
		self.assertEqual((si("C1"), si("C2")), ("7", "8"))  # set once: kept; missing: filled in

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
		res = self._upload(_book([{**_sec("C1", required_room_capacity=35), "course_name": ""}, _sec("C3")]))
		self.assertEqual(res["counts"]["Course_Plan updated"], 1)
		self.assertEqual(res["counts"]["Course_Plan added"], 1)
		secs = {s.course_code: s for s in frappe.get_all("TT Section", filters={"plan": self.plan}, fields=["course_code", "course_name", "required_room_capacity"])}
		self.assertEqual(sorted(secs), ["C1", "C2", "C3"])  # C2 kept
		self.assertEqual(secs["C1"].required_room_capacity, 35)
		self.assertEqual(secs["C1"].course_name, "C1 title")  # empty cell kept the stored value

		res = self._upload(_book([_sec("C1", required_room_capacity=35)]))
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

		user = frappe.get_doc({"doctype": "User", "email": f"po-{self.h.lower()}@example.com", "first_name": "PO", "send_welcome_email": 0}).insert()
		user.add_roles("Timetable Viewer", "PC_RW")
		za = frappe.get_all("TT School", filters={"school_code": "ZA"}, pluck="name")
		self.assertTrue(za, "test setup should create school ZA")
		for school in za:
			frappe.get_doc({"doctype": "TT Role School", "user": user.name, "role": "PC_RW", "school": school}).insert()
		from frappe.permissions import add_permission, update_permission_property

		for ptype in ("read", "write", "create"):
			add_permission("TT Section", "PC_RW")
			update_permission_property("TT Section", "PC_RW", 0, ptype, 1)
		add_permission("TT Plan", "PC_RW")
		frappe.set_user(user.name)
		url = self._file(_book([_sec("C1", faculty_id="new.person@example.edu"), _sec("C2", school="ZB", category="CORE_ZB")]))
		rows = {r["key"]: r for r in course_plan.preview(self.plan, url)["rows"]}
		self.assertEqual(rows["C2 section 1"]["action"], "error")
		res = course_plan.import_upload(self.plan, url)
		self.assertEqual(res["counts"]["Course_Plan added"], 1)
		self.assertEqual(len(res["skipped"]), 1)
		self.assertIn("ZB", res["skipped"][0])
		self.assertTrue(frappe.db.exists("TT Faculty", {"plan": self.plan, "faculty_id": "new.person@example.edu"}))

	# ------------------------------------------------------------------ sample template
	def _template(self) -> bytes:
		from timetable_app.api import course_plan

		course_plan.download_template(self.plan)
		return frappe.local.response.filecontent

	def test_template_headers_match_upload_and_unchanged_template_adds_nothing(self):
		import io

		import openpyxl

		from timetable_app.api import course_plan

		content = self._template()
		wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
		header = lambda ws: [c for c in next(ws.iter_rows(values_only=True))]  # noqa: E731
		file_cols = to_file_sheets({k: (INPUT_SHEETS[k], []) for k in ("Sections", "Categories")})
		self.assertEqual(header(wb["Course_Plan"]), file_cols["Course_Plan"][0])
		self.assertEqual(header(wb["Categories"]), file_cols["Categories"][0])
		self.assertEqual(wb["Course_Plan"].max_row, 1)  # headers only: the example lives on its own sheet
		example = dict(zip(header(wb["Course_Plan example"]), next(wb["Course_Plan example"].iter_rows(min_row=2, values_only=True)), strict=True))
		# the example uses this campus's own Master Data
		self.assertEqual((example["faculty_id"], example["program_ids"], example["school"]), ("ann.lee@example.edu", "PA", "ZA"))

		url = self._file(content)
		pv = course_plan.preview(self.plan, url)
		self.assertEqual(pv["rows"], [])
		self.assertEqual(pv["ignored_sheets"], [])
		res = course_plan.import_upload(self.plan, url)
		self.assertFalse(frappe.db.exists("TT Section", {"plan": self.plan}))
		self.assertEqual(res["skipped"], [])

	def test_template_needs_read_access(self):
		from timetable_app.api import course_plan

		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			course_plan.download_template(self.plan)

	# ------------------------------------------------------------------ faculty availability after import
	def test_imported_faculty_start_free_and_unchecked(self):
		from timetable_app.timetable_generator.utils import DAY_FIELDS, plan_week

		res = self._upload(_book([_sec("C1", faculty_id="new.person@example.edu, ann.lee@example.edu")], [{"Name": "Core", "ID": "CORE", "choice_type": "NONE"}]))
		self.assertEqual(res["faculty_added"], ["ann.lee@example.edu", "new.person@example.edu"])
		self.assertEqual(res["faculty_to_check"], 2)
		doc = frappe.get_doc("TT Faculty", {"plan": self.plan, "faculty_id": "new.person@example.edu"})
		teaching = {d.lower() for d in plan_week(self.plan).days}
		self.assertEqual({d: doc.get(d) for d in DAY_FIELDS}, {d: "ALL" if d in teaching else "NONE" for d in DAY_FIELDS})
		self.assertEqual(doc.availability_checked, 0)

		doc.remarks = "on leave in March"
		doc.save()  # no day changed: still to check
		self.assertEqual(doc.availability_checked, 0)
		doc.mon = "0,1"  # busy from slot 2 on Monday
		doc.save()
		self.assertEqual((doc.mon, doc.availability_checked), ("0,1", 1))

		other = frappe.get_doc("TT Faculty", {"plan": self.plan, "faculty_id": "ann.lee@example.edu"})
		other.availability_checked = 1  # really free all week: ticked by hand
		other.save()
		self.assertEqual(frappe.db.get_value("TT Faculty", other.name, "availability_checked"), 1)

		from timetable_app.api.course_plan import faculty_to_check

		self.assertEqual(faculty_to_check(self.plan), 0)
		# a later upload does not reset what was checked
		self._upload(_book([_sec("C1", faculty_id="new.person@example.edu"), _sec("C2", faculty_id="new.person@example.edu")]))
		self.assertEqual(frappe.db.get_value("TT Faculty", doc.name, ["mon", "availability_checked"]), ("0,1", 1))

	def test_faculty_added_by_hand_counts_as_checked(self):
		doc = frappe.get_doc({"doctype": "TT Faculty", "plan": self.plan, "faculty_id": "hand@example.edu"}).insert()
		self.assertEqual(doc.availability_checked, 1)

	def test_viewer_cannot_mark_busy_slots(self):
		self._upload(_book([_sec("C1", faculty_id="new.person@example.edu")], [{"Name": "Core", "ID": "CORE", "choice_type": "NONE"}]))
		user = frappe.get_doc({"doctype": "User", "email": f"viewer-{self.h.lower()}@example.com", "first_name": "V", "send_welcome_email": 0}).insert()
		user.add_roles("Timetable Viewer")
		frappe.set_user(user.name)
		doc = frappe.get_doc("TT Faculty", {"plan": self.plan, "faculty_id": "new.person@example.edu"})
		doc.mon = "0"
		with self.assertRaises(frappe.PermissionError):
			doc.save()

	def test_finalised_plan_refused(self):
		frappe.db.set_value("TT Plan", self.plan, "status", "Finalised")
		self.assertRaises(frappe.ValidationError, self._upload, _book([_sec("C1")]))


if __name__ == "__main__":
	unittest.main()
