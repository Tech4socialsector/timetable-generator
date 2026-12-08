"""APU "Timetabling App UI – Functional Workflow" requirements (one test class per area).

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_requirements
"""

import unittest

import frappe

from timetable_app.api.master_checks import generation_checks
from timetable_app.tests.test_integration import _connect


def _codes(issues):
	return sorted(i["code"] for i in issues if i["level"] == "error")


class GenerationRequirements(unittest.TestCase):
	def _section(self, **kw):
		row = {"SI no": "1", "course_code": "C1", "section_number": 1, "course_name": "Title", "category": "CORE", "faculty_id": "a@x.edu"}
		row.update(kw)
		return row

	def test_six_course_plan_columns_are_required(self):
		self.assertEqual(_codes(generation_checks({"Sections": [self._section()]})), [])
		for column, label in (("SI no", "SI no"), ("course_name", "Course_Title"), ("faculty_id", "faculty_id"), ("category", "category")):
			issues = generation_checks({"Sections": [self._section(**{column: ""})]})
			self.assertEqual(_codes(issues), ["required_missing"], column)
			self.assertIn(label, issues[0]["message"])

	def test_scheduling_type_always_and_count_where_the_type_uses_it(self):
		def cat(kind, count=""):
			return {"ID": "X", "Name": "X", "choice_type": kind, "choice_count": count}

		self.assertEqual(_codes(generation_checks({"Categories": [cat("")]})), ["scheduling_type_missing"])
		for kind in ("NONE", "COMPLETE", "None"):  # these do not use a count
			self.assertEqual(_codes(generation_checks({"Categories": [cat(kind)]})), [], kind)
		for kind in ("CONSTRAINED", "GROUPED", "Virtual_staffed", "VIRTUAL_OPEN"):
			self.assertEqual(_codes(generation_checks({"Categories": [cat(kind)]})), ["scheduling_count_missing"], kind)
			self.assertEqual(_codes(generation_checks({"Categories": [cat(kind, "2")]})), [], kind)


class SemesterPlanSetup(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def tearDown(self):
		frappe.db.rollback()

	def test_year_month_career(self):
		from timetable_app.api import data_io

		name = data_io.create_plan(f"_TT Plan {frappe.generate_hash(length=6)}", plan_year=2027, plan_month="January", career="PG")
		p = frappe.db.get_value("TT Plan", name, ["plan_year", "plan_month", "career", "academic_year"], as_dict=True)
		self.assertEqual((p.plan_year, p.plan_month, p.career, p.academic_year), (2027, "January", "PG", "January 2027"))
		self.assertEqual(frappe.db.get_value("TT Plan", data_io.create_plan(f"_TT Plan {frappe.generate_hash(length=6)}"), "career"), "ALL")
		for bad in ({"career": "MBA"}, {"plan_month": "Jan"}, {"plan_year": 27}):
			with self.assertRaises(frappe.ValidationError, msg=str(bad)):
				data_io.create_plan(f"_TT Plan {frappe.generate_hash(length=6)}", **bad)

	def test_export_filtered_course_plan_rows(self):
		from timetable_app.api import data_io
		from timetable_app.engine.workbook import read_workbook

		plan = data_io.create_plan(f"_TT Plan {frappe.generate_hash(length=6)}")
		for i, code in enumerate(("C1", "C2", "C3"), start=1):
			frappe.get_doc({"doctype": "TT Section", "plan": plan, "serial_no": str(i), "course_code": code, "section_number": 1, "theory_durations": "1"}).insert()
		data_io.export_course_plan_rows(plan, [["C3", 1], ["C1", "1"]])
		back = read_workbook(frappe.local.response.filecontent)["Sections"]
		self.assertEqual(sorted((r["course_code"], r["SI no"]) for r in back), [("C1", "1"), ("C3", "3")])
		with self.assertRaises(frappe.ValidationError):
			data_io.export_course_plan_rows(plan, [["C1"]])

	def test_patch_reads_year_and_month_from_the_cycle(self):
		from timetable_app.patches.v1_0 import plan_year_month_from_cycle

		name = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {frappe.generate_hash(length=6)}", "academic_year": "Aug 2026"}).insert().name
		frappe.db.set_value("TT Plan", name, {"plan_year": 0, "plan_month": "", "career": ""})
		plan_year_month_from_cycle.execute()
		self.assertEqual(frappe.db.get_value("TT Plan", name, ["plan_year", "plan_month", "career"]), (2026, "August", "ALL"))


if __name__ == "__main__":
	unittest.main()
