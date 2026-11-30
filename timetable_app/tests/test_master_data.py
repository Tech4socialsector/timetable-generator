"""Master data: per-campus uniqueness, campus checks, permissions and copying from a plan.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_master_data
"""

import unittest

import frappe

from timetable_app.tests.test_integration import _connect, _workbook_bytes


class MasterData(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		self.campus = f"_TT Campus {frappe.generate_hash(length=6)}"
		self.other = f"_TT Campus {frappe.generate_hash(length=6)}"
		for c in (self.campus, self.other):
			frappe.get_doc({"doctype": "TT Campus", "campus_name": c}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _school(self, code="sod", campus=None):
		return frappe.get_doc({"doctype": "TT School", "campus": campus or self.campus, "school_code": code}).insert()

	def test_codes_unique_per_campus(self):
		s = self._school()
		self.assertEqual((s.school_code, s.school_name), ("SOD", "SOD"))  # upper-cased, name defaults to code
		with self.assertRaises(frappe.DuplicateEntryError):
			self._school("SOD")
		self._school("SOD", campus=self.other)  # same code on another campus is fine

	def test_link_must_be_same_campus(self):
		s = self._school(campus=self.other)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "TT Programme Master", "campus": self.campus, "program_id": "madev", "school": s.name}).insert()

	def test_cohort_fetches_school(self):
		s = self._school()
		p = frappe.get_doc({"doctype": "TT Programme Master", "campus": self.campus, "program_id": "madev", "school": s.name}).insert()
		c = frappe.get_doc({"doctype": "TT Cohort", "campus": self.campus, "cohort_id": "madev26", "programme": p.name}).insert()
		self.assertEqual((p.program_id, c.cohort_id, c.school), ("MADEV", "MADEV26", s.name))

	def test_slot_times(self):
		doc = {"doctype": "TT Time Slot", "campus": self.campus, "slot_index": 1}
		frappe.get_doc({**doc, "start_time": "9:00", "end_time": "10:30"}).insert()  # 9:00 < 10:30 as times, not strings
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({**doc, "slot_index": 2, "start_time": "11:00", "end_time": "10:00"}).insert()

	def test_summary_and_viewer_cannot_edit(self):
		from timetable_app.api import master_data

		self._school()
		s = master_data.get_summary(self.campus)
		self.assertIn(self.campus, s["campuses"])
		self.assertEqual(s["counts"]["schools"], 1)
		self.assertTrue(s["can_edit"]["schools"])
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			master_data.get_summary(self.campus)

	def test_copy_from_plan(self):
		from timetable_app.api import data_io, master_data

		plan = data_io.create_plan(f"_TT Test {frappe.generate_hash(length=6)}", campus=self.campus)
		f = frappe.get_doc({"doctype": "File", "file_name": "tt_md.xlsx", "content": _workbook_bytes(), "is_private": 1}).insert()
		data_io.import_workbook(plan, f.file_url)
		first = master_data.copy_from_plan(plan, self.campus)
		self.assertTrue(all(first["created"][k] > 0 for k in ("programmes", "cohorts", "rooms", "faculty", "slots")), first)
		self.assertFalse(any(first["existing"].values()), first)
		again = master_data.copy_from_plan(plan, self.campus)  # safe to run twice
		self.assertFalse(any(again["created"].values()), again)
		self.assertEqual(again["existing"], first["created"])

	# ------------------------------------------------------------------ Excel upload
	def _file(self, sheets):
		from timetable_app.engine.workbook import write_workbook

		return frappe.get_doc({"doctype": "File", "file_name": "tt_master.xlsx", "content": write_workbook(sheets), "is_private": 1}).insert().file_url

	def _good_sheets(self):
		import datetime

		return {
			"Schools": (["school_code", "school_name"], [["sod", "School of Development"]]),
			"Programmes": (["program_id", "program_name", "school_code", "level"], [["madev", "MA Development", "SOD", "pg"]]),
			"Cohorts": (["cohort_id", "program_id", "intake_year"], [["madev26", "MADEV", 2026]]),
			"Rooms": (["room_id", "room_name", "room_type", "capacity"], [["B3-1-08", "Hampi 108", "classroom", 50]]),
			"Faculty": (["faculty_id", "faculty_name", "school_code", "evening"], [["Jane.Doe@apu.edu.in", "Jane Doe", "sod", "yes"]]),
			"Slots": (["slot_index", "label", "start_time", "end_time", "regular"], [[1, "Slot 1", datetime.time(8, 30), "10:30", 1]]),
		}

	def test_upload_creates_then_updates(self):
		from timetable_app.api import master_upload

		url = self._file(self._good_sheets())
		pv = master_upload.preview(self.campus, url)
		self.assertEqual(pv["total_errors"], 0, pv["errors"])
		self.assertTrue(all(v["create"] == 1 for v in pv["lists"].values()), pv["lists"])
		res = master_upload.import_file(self.campus, url)
		self.assertEqual(res["total_errors"], 0, res["errors"])
		self.assertEqual(sum(res["created"].values()), 6)
		school = frappe.db.get_value("TT School", {"campus": self.campus, "school_code": "SOD"}, "name")
		prog = frappe.get_value("TT Programme Master", {"campus": self.campus, "program_id": "MADEV"}, ["school", "level"], as_dict=True)
		self.assertEqual((prog.school, prog.level), (school, "PG"))
		cohort = frappe.get_value("TT Cohort", {"campus": self.campus, "cohort_id": "MADEV26"}, ["school", "intake_year"], as_dict=True)
		self.assertEqual((cohort.school, cohort.intake_year), (school, 2026))
		fac = frappe.get_value("TT Faculty Master", {"campus": self.campus}, ["faculty_id", "evening", "school"], as_dict=True)
		self.assertEqual((fac.faculty_id, fac.evening, fac.school), ("jane.doe@apu.edu.in", 1, school))
		self.assertEqual(str(frappe.db.get_value("TT Time Slot", {"campus": self.campus, "slot_index": 1}, "start_time")), "8:30:00")

		# second upload: a new name, an empty cell (kept) and one new room
		url2 = self._file({"Rooms": (["room_id", "room_name", "capacity"], [["B3-1-08", "Hampi 108 (new)", None], ["B3-1-09", "", 30]])})
		res = master_upload.import_file(self.campus, url2)
		self.assertEqual((res["created"]["rooms"], res["updated"]["rooms"]), (1, 1))
		room = frappe.get_value("TT Room Master", {"campus": self.campus, "room_id": "B3-1-08"}, ["room_name", "capacity"], as_dict=True)
		self.assertEqual((room.room_name, room.capacity), ("Hampi 108 (new)", 50))

	def test_upload_reports_bad_rows_and_keeps_good_ones(self):
		from timetable_app.api import master_upload

		url = self._file({
			"Schools": (["school_code"], [["SOD"], [""], ["SOD"]]),
			"Programmes": (["program_id", "school_code"], [["MADEV", "SOD"], ["MAEDU", "SOE"]]),
			"Slots": (["slot_index", "start_time", "end_time"], [[1, "9:00", "25:00"], ["x", "", ""], [2, "11:00", "10:00"]]),
		})  # fmt: skip
		pv = master_upload.preview(self.campus, url)
		rows = {(e["sheet"], e["row"]) for e in pv["errors"]}
		# row 3 of Schools is blank and simply skipped; row 4 repeats SOD
		self.assertEqual(rows, {("Schools", 4), ("Programmes", 3), ("Slots", 2), ("Slots", 3)}, pv["errors"])
		res = master_upload.import_file(self.campus, url)
		self.assertEqual((res["created"]["schools"], res["created"]["programmes"]), (1, 1))
		self.assertEqual(res["created"]["slots"], 0)  # slot 2 passes the file check but the controller rejects 11:00-10:00
		self.assertIn(("Slots", 4), {(e["sheet"], e["row"]) for e in res["errors"]})

	def test_upload_accepts_input_workbook_names_and_template_round_trip(self):
		from timetable_app.api import master_upload

		url = self._file({
			"Programs": (["program_id", "program_name"], [["MADEV", "MA Development"]]),
			"Rooms": (["id", "name", "type", "classroom_capacity", "room_layout", "Mon"], [["R1", "Room 1", "LAB", 30, "U-SHAPE", "ALL"]]),
			"Faculty": (["id", "name", "Evening?"], [["a@x.edu", "A", "No"]]),
		})  # fmt: skip
		res = master_upload.import_file(self.campus, url)
		self.assertEqual(res["total_errors"], 0, res["errors"])
		self.assertEqual((res["created"]["programmes"], res["created"]["rooms"], res["created"]["faculty"]), (1, 1, 1))

		master_upload.import_file(self.campus, self._file(self._good_sheets()))
		master_upload.download_template(self.campus)
		f = frappe.get_doc({"doctype": "File", "file_name": "tt_back.xlsx", "content": frappe.local.response.filecontent, "is_private": 1}).insert()
		pv = master_upload.preview(self.campus, f.file_url)
		self.assertEqual(pv["total_errors"], 0, pv["errors"])
		self.assertFalse(any(v["create"] for v in pv["lists"].values()), pv["lists"])  # everything matches existing records

	def test_upload_needs_permission(self):
		from timetable_app.api import master_upload

		url = self._file(self._good_sheets())
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			master_upload.preview(self.campus, url)
