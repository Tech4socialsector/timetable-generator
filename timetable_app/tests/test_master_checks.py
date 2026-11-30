"""Upload validations against Master Data (APU functional workflow, Part 2).

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_master_checks
"""

import unittest

import frappe

from timetable_app.api.master_checks import category_checks, load_masters, master_checks, validate_rows
from timetable_app.tests.test_integration import _connect


def _sec(code, **kw):
	return {"course_code": code, "section_number": 1, "category": "CORE", "theory_durations": "1,1", "school": "SOD",
			"program_ids": "MADEV", "required_cohorts": "MADEV26", **kw}  # fmt: skip


class MasterChecks(unittest.TestCase):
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
		frappe.get_doc({"doctype": "TT Campus", "campus_name": self.campus}).insert()

		def add(dt, **v):
			return frappe.get_doc({"doctype": dt, "campus": self.campus, **v}).insert()

		school = add("TT School", school_code="SOD").name
		prog = add("TT Programme Master", program_id="MADEV", school=school).name
		add("TT Cohort", cohort_id="MADEV26", programme=prog)
		add("TT Cohort", cohort_id="OLD25", programme=prog, disabled=1)
		add("TT Room Master", room_id="H101", building="Hampi", room_type="CLASSROOM", capacity=50, layouts="U-SHAPE")
		add("TT Room Master", room_id="H102", building="Hampi", room_type="CLASSROOM", capacity=80)
		add("TT Room Master", room_id="CHEM", building="Science", room_type="LAB", capacity=24, lab_type="CHEMISTRY")
		self.masters = load_masters(self.campus.upper())  # campus is matched ignoring case

	def tearDown(self):
		frappe.db.rollback()

	def codes(self, issues, level="error"):
		return sorted({(i["code"], i["ref"]) for i in issues if i["level"] == level})

	def test_clean_input_passes(self):
		rows = {"Categories": [{"ID": "CORE", "choice_type": "NONE"}],
				"Sections": [_sec("DEV101", required_room_capacity=40, preferred_theory_layouts="u-shape"),
							 _sec("CHM201", lab_durations="2", required_lab_type="Chemistry", required_room_capacity=20, preferred_lab_buildings="science")]}  # fmt: skip
		self.assertEqual(validate_rows(rows, self.campus), [])

	def test_category_rules(self):
		rows = {
			"Categories": [{"ID": "CORE", "choice_type": "NONE"}, {"ID": "ELEC1", "choice_type": "GROUPED", "choice_count": 1},
						   {"ID": "SPARE", "choice_type": "NONE", "choice_count": 0}],
			"Sections": [_sec("DEV101"), _sec("EDU101", school="SOE")],
		}  # fmt: skip
		issues = category_checks(rows)
		self.assertEqual(self.codes(issues), [("category_multi_school", "core"), ("category_unused", "ELEC1")])
		self.assertEqual(self.codes(issues, "warning"), [("category_unused", "SPARE")])  # no scheduling rule: only a note

	def test_unknown_master_values(self):
		rows = {"Sections": [_sec("DEV101", school="SOE", program_ids="MADEV, MAEDU", required_cohorts="['MADEV26', 'MAEDU26']", optional_cohorts="OLD25, ALL")]}
		self.assertEqual(self.codes(master_checks(rows, self.masters)), [
			("unknown_cohort", "MAEDU26"), ("unknown_cohort", "OLD25"),  # OLD25 is disabled
			("unknown_programme_master", "MAEDU"), ("unknown_school", "SOE"),
		])  # fmt: skip

	def test_room_and_lab_rules(self):
		rows = {
			"Categories": [{"ID": "CORE", "choice_type": "NONE"}, {"ID": "ONLINE", "choice_type": "VIRTUAL_OPEN"}],
			"Sections": [
				_sec("A1", required_room_capacity=90),  # biggest classroom has 80
				_sec("A2", required_room_capacity=60, preferred_theory_layouts="U-SHAPE"),  # the U-shape room has 50
				_sec("A3", preferred_theory_buildings="Kaveri"),  # building not in the master
				_sec("A4", required_room_capacity=500, category="ONLINE"),  # online: no room check
				_sec("L1", theory_durations="", lab_durations="2", required_lab_type="CHEMISTRY", required_room_capacity=30),
				_sec("L2", theory_durations="", lab_durations="2", required_lab_type="PHYSICS"),
			],
			"Rooms": [{"id": "H101", "classroom_capacity": 60}, {"id": "X9", "classroom_capacity": 10}],
		}
		self.assertEqual(self.codes(master_checks(rows, self.masters)), [
			("lab_attr_master", "L2__Section_1"), ("lab_capacity_master", "L1__Section_1"),
			("room_attr_master", "A3__Section_1"), ("room_capacity_master", "A1__Section_1"),
			("room_capacity_master", "A2__Section_1"), ("room_capacity_master", "H101"), ("room_not_in_master", "X9"),
		])  # fmt: skip

	def test_no_master_data_is_one_warning(self):
		rows = {"Sections": [_sec("DEV101", school="ANY")]}
		issues = validate_rows(rows, "No such campus")
		self.assertEqual([(i["level"], i["code"]) for i in issues], [("warning", "no_master_data")])

	def test_readiness_includes_master_checks(self):
		from timetable_app.api import data_io, scheduler
		from timetable_app.tests.test_integration import _workbook_bytes

		plan = data_io.create_plan(f"_TT Test {frappe.generate_hash(length=6)}", campus=self.campus)
		f = frappe.get_doc({"doctype": "File", "file_name": "tt_mc.xlsx", "content": _workbook_bytes(), "is_private": 1}).insert()
		pv = data_io.preview_workbook(f.file_url, plan)
		self.assertTrue(any(i["code"] == "unknown_cohort" for i in pv["issues"]), pv["issues"])
		data_io.import_workbook(plan, f.file_url)
		r = scheduler.check_readiness(plan)
		self.assertFalse(r["ok"])  # the sample cohorts are not in this campus's Master Data
		self.assertTrue(any(i["code"] == "unknown_cohort" for i in r["issues"]))
