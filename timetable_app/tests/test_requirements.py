"""APU "Timetabling App UI - Functional Workflow" requirements (one test class per area).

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


class WeightScale(unittest.TestCase):
	def test_one_lakh_keeps_the_original_penalty(self):
		from timetable_app.engine.runner import WEIGHT_SCALE, _scaled

		self.assertEqual(WEIGHT_SCALE, 100_000)
		self.assertEqual(_scaled(5000, 100_000), 5000)
		self.assertEqual(_scaled(5000, 200_000), 10_000)
		self.assertEqual(_scaled(5000, 150), 8)  # fine steps now count
		self.assertEqual(_scaled(5000, 0), 0)

	def test_old_versions_are_read_on_their_scale(self):
		from timetable_app.api.scheduler import _version_weights

		old = _version_weights({"meeting": 200, "faculty_rest": 0})  # recorded out of 100
		self.assertEqual((old["meeting"], old["faculty_rest"], old["balance"]), (200_000, 0, 100_000))
		new = _version_weights({"weight_scale": 100_000, "meeting": 150_000})
		self.assertEqual((new["meeting"], new["balance"]), (150_000, 100_000))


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

	def test_patch_moves_weights_to_the_lakh_scale_once(self):
		from timetable_app.patches.v1_0 import weights_to_lakh_scale

		old = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {frappe.generate_hash(length=6)}"}).insert().name
		new = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {frappe.generate_hash(length=6)}"}).insert().name
		self.assertEqual(frappe.db.get_value("TT Plan", new, "w_meeting"), 100_000)  # new default
		from timetable_app.timetable_generator.doctype.tt_plan.tt_plan import WEIGHT_FIELDS

		# a plan saved before the change: every weight on the 100 scale
		frappe.db.set_value("TT Plan", old, {**dict.fromkeys(WEIGHT_FIELDS, 100), "w_faculty_rest": 200, "w_balance": 0})
		weights_to_lakh_scale.execute()
		weights_to_lakh_scale.execute()  # already converted: left alone
		self.assertEqual(frappe.db.get_value("TT Plan", old, ["w_meeting", "w_faculty_rest", "w_balance"]), (100_000, 200_000, 0))
		self.assertEqual(frappe.db.get_value("TT Plan", new, "w_meeting"), 100_000)

	def test_patch_reads_year_and_month_from_the_cycle(self):
		from timetable_app.patches.v1_0 import plan_year_month_from_cycle

		name = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {frappe.generate_hash(length=6)}", "academic_year": "Aug 2026"}).insert().name
		frappe.db.set_value("TT Plan", name, {"plan_year": 0, "plan_month": "", "career": ""})
		plan_year_month_from_cycle.execute()
		self.assertEqual(frappe.db.get_value("TT Plan", name, ["plan_year", "plan_month", "career"]), (2026, "August", "ALL"))


class ValidationsOnEdit(unittest.TestCase):
	"""The upload validations also apply when a course is changed in the app."""

	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		h = frappe.generate_hash(length=5)
		self.campus = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Campus {h}"}).insert().name
		for code in ("SA", "SB"):
			frappe.get_doc({"doctype": "TT School", "campus": self.campus, "school_code": code, "school_name": code}).insert()
		frappe.get_doc({"doctype": "TT Room Master", "campus": self.campus, "room_id": "R1", "room_name": "R1", "room_type": "CLASSROOM", "capacity": 40}).insert()
		frappe.get_doc({"doctype": "TT Cohort", "campus": self.campus, "cohort_id": "MA26"}).insert()
		self.plan = frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {h}", "campus": self.campus}).insert().name
		self.sec = self._ins("C1", school="SA", category="CAT_A")

	def tearDown(self):
		frappe.db.rollback()

	def _ins(self, code, **kw):
		values = {"doctype": "TT Section", "plan": self.plan, "course_code": code, "theory_durations": "1", "required_room_capacity": 30, **kw}
		return frappe.get_doc(values).insert().name

	def _save(self, **kw):
		doc = frappe.get_doc("TT Section", self.sec)
		doc.update(kw)
		doc.save()

	def test_good_edit_saves(self):
		self._save(required_room_capacity=40, required_cohorts="MA26")

	def test_capacity_above_the_room_master(self):
		with self.assertRaises(frappe.ValidationError) as e:
			self._save(required_room_capacity=41)
		self.assertIn("40", str(e.exception))

	def test_cohort_and_school_must_exist(self):
		self.assertRaises(frappe.ValidationError, self._save, required_cohorts="NOPE26")
		self.assertRaises(frappe.ValidationError, self._save, school="ZZ")

	def test_lab_without_a_capacity_is_not_limited(self):
		frappe.get_doc({"doctype": "TT Room Master", "campus": self.campus, "room_id": "L1", "room_name": "L1", "room_type": "LAB", "lab_type": "CHEM LAB"}).insert()
		self._ins("C9", school="SA", category="CAT_A", lab_durations="2", required_lab_type="CHEM LAB", required_room_capacity=30)
		frappe.get_doc({"doctype": "TT Room Master", "campus": self.campus, "room_id": "L2", "room_name": "L2", "room_type": "LAB", "lab_type": "BIO LAB", "capacity": 20}).insert()
		with self.assertRaises(frappe.ValidationError):  # the only bio lab holds 20
			self._ins("C10", school="SA", category="CAT_A", lab_durations="2", required_lab_type="BIO LAB", required_room_capacity=30)

	def test_cross_school_category_may_span_schools(self):
		from timetable_app.api.common import plan_rows
		from timetable_app.api.master_checks import category_checks

		frappe.get_doc({"doctype": "TT Category", "plan": self.plan, "category_id": "CRX", "choice_type": "CONSTRAINED", "choice_count": 1, "cross_school": 1}).insert()
		self._ins("X1", school="SA", category="CRX")
		self._ins("X2", school="SB", category="CRX")  # allowed: CRX is cross-school
		self.assertFalse([i for i in category_checks(plan_rows(self.plan)) if i["code"] == "category_multi_school"])

	def test_category_belongs_to_one_school(self):
		with self.assertRaises(frappe.ValidationError) as e:
			self._ins("C2", school="SB", category="CAT_A")
		self.assertIn("SA", str(e.exception))
		self._ins("C3", school="SA", category="CAT_A")  # same school: fine


class PlanRulesAndRooms(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		frappe.set_user("Administrator")
		h = frappe.generate_hash(length=5)
		self.campus = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Campus {h}"}).insert().name
		self.school = frappe.get_doc({"doctype": "TT School", "campus": self.campus, "school_code": "SA", "school_name": "SA"}).insert().name

		def plan(start, end, campus=None):
			return frappe.get_doc({"doctype": "TT Plan", "plan_name": f"_TT Plan {frappe.generate_hash(length=6)}", "campus": campus or self.campus,
								   "start_date": start, "end_date": end}).insert().name  # fmt: skip

		self.plan = plan("2027-01-18", "2027-05-08")
		self.overlap = plan("2027-04-01", "2027-08-01")
		self.later = plan("2027-07-01", "2027-11-01")
		other = frappe.get_doc({"doctype": "TT Campus", "campus_name": f"_TT Other {h}"}).insert().name
		self.elsewhere = plan("2027-01-01", "2027-12-31", other)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _person(self, role):
		from timetable_app.api import roles

		user = frappe.get_doc({"doctype": "User", "email": f"{role.lower()}-{frappe.generate_hash(length=5)}@example.com", "first_name": role, "send_welcome_email": 0}).insert().name
		roles.save_person_access(user, roles=[{"role": role, "schools": [self.school]}])
		return user

	def test_audit_log_records_what_when_who(self):
		from timetable_app.api.activity import get_audit_log

		def add(code):
			return frappe.get_doc({"doctype": "TT Section", "plan": self.plan, "course_code": code, "course_name": "Old title", "theory_durations": "1"}).insert().name

		keep, gone = add("C1"), add("C2")
		doc = frappe.get_doc("TT Section", keep)
		doc.course_name = "New title"
		doc.save()
		frappe.delete_doc("TT Section", gone)
		log = get_audit_log(self.plan)
		by = {(r["record"], r["action"]) for r in log}
		self.assertTrue({("C1", "Added"), ("C1", "Changed"), ("C2", "Deleted")} <= by, by)
		changed = next(r for r in log if r["record"] == "C1" and r["action"] == "Changed")
		self.assertIn({"field": "Course Title", "before": "Old title", "after": "New title"}, changed["changes"])
		self.assertEqual(changed["user"], "Administrator")
		self.assertTrue(changed["at"])

	def test_overlapping_plans_on_the_same_campus(self):
		from timetable_app.api.scheduler import overlapping_plans

		self.assertEqual([o.name for o in overlapping_plans(self.plan)], [self.overlap])

	def test_who_can_change_preferences(self):
		from timetable_app.api.scheduler import save_preferences

		po, pc = self._person("PO_RW"), self._person("PC_RW")
		save_preferences(self.plan, {"w_meeting": 150_000, "time_limit": 20})  # programme office: everything
		frappe.set_user(po)
		save_preferences(self.plan, {"w_faculty_rest": 250_000, "preferences_off": "layout"})
		with self.assertRaises(frappe.PermissionError):
			save_preferences(self.plan, {"time_limit": 5})  # solver settings stay with the programme office
		frappe.set_user(pc)
		with self.assertRaises(frappe.PermissionError):
			save_preferences(self.plan, {"w_meeting": 1})
		frappe.set_user("Administrator")
		p = frappe.db.get_value("TT Plan", self.plan, ["w_meeting", "w_faculty_rest", "time_limit", "preferences_off"], as_dict=True)
		self.assertEqual((p.w_meeting, p.w_faculty_rest, p.time_limit, p.preferences_off), (150_000, 250_000, 20, "layout"))


if __name__ == "__main__":
	unittest.main()
