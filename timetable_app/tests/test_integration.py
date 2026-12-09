"""End-to-end tests of the Frappe app on a real site, using synthetic data.

Each test creates its own throw-away plan ("_TT Test ...") and deletes it afterwards,
so it is safe to run on a development site:

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_integration

(It also runs under ``bench --site <test-site> run-tests --app timetable_app``.)
"""

import os
import unittest
from unittest import mock

import frappe

from timetable_app.engine.workbook import INPUT_SHEETS, read_workbook, to_file_sheets, write_workbook


def _connect():
	if getattr(frappe.local, "db", None):
		return False
	site = os.environ.get("TT_TEST_SITE")
	if not site:
		raise unittest.SkipTest("set TT_TEST_SITE=<site> (or run through bench run-tests)")
	frappe.init(site=site, sites_path=os.environ.get("TT_SITES_PATH", "."))
	frappe.connect()
	return True


def _workbook_bytes(file_names: bool = False, extra_cols: dict | None = None) -> bytes:
	"""Test workbook. Old format (Sections, course_code, choice_type) unless ``file_names`` is set,
	which writes the new names (Course_Plan, Course_ID, Course_Title, Scheduling_Type, Scheduling_Count)."""
	from timetable_app.tests.test_engine import rows

	data = rows()
	sheets = {}
	for n, cols in INPUT_SHEETS.items():
		cols = [*(extra_cols or {}).get(n, []), *cols]
		sheets[n] = (cols, [[r.get(c) for c in cols] for r in data.get(n, [])])
	return write_workbook(to_file_sheets(sheets) if file_names else sheets)


def _run_now(method, **kwargs):
	"""Stand-in for frappe.enqueue: run the generation job synchronously."""
	frappe.get_attr(method)(version=kwargs["version"])


class TimetableIntegration(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls._own_connection = _connect()
		frappe.set_user("Administrator")
		from timetable_app.setup import ensure_roles

		ensure_roles()

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def setUp(self):
		from timetable_app.api import data_io

		self._made_campus = not frappe.db.exists("TT Campus", "Test")  # plan campus links to TT Campus
		if self._made_campus:
			frappe.get_doc({"doctype": "TT Campus", "campus_name": "Test"}).insert()
		self.plan = data_io.create_plan(f"_TT Test {frappe.generate_hash(length=6)}", campus="Test", start_date="2027-01-18", end_date="2027-05-08")
		self.file = frappe.get_doc({"doctype": "File", "file_name": "tt_test.xlsx", "content": _workbook_bytes(), "is_private": 1}).insert()
		frappe.db.commit()

	def tearDown(self):
		frappe.db.rollback()
		frappe.cache.delete_keys("tt_cancel::")
		for v in frappe.get_all("TT Version", filters={"plan": self.plan}, pluck="name"):
			frappe.db.set_value("TT Version", v, {"approval_status": "Draft", "run_status": "Completed"})
		frappe.db.set_value("TT Plan", self.plan, {"active_version": None, "status": "Setup"})
		frappe.delete_doc("TT Plan", self.plan, force=1, ignore_permissions=True)
		frappe.delete_doc("File", self.file.name, force=1, ignore_permissions=True)
		if self._made_campus and not frappe.db.exists("TT Plan", {"campus": "Test"}):
			frappe.delete_doc("TT Campus", "Test", force=1, ignore_permissions=True)
		frappe.db.commit()

	# ------------------------------------------------------------------ helpers
	def _import(self):
		from timetable_app.api import data_io

		return data_io.import_workbook(self.plan, self.file.file_url)

	def _generate(self):
		from timetable_app.api import scheduler

		self._import()
		self.assertTrue(scheduler.check_readiness(self.plan)["ok"])
		with mock.patch.object(frappe, "enqueue", side_effect=_run_now):
			v = scheduler.generate(self.plan, label="Test run", time_limit=1)
		return v

	# ------------------------------------------------------------------ tests
	def test_plan_defaults(self):
		p = frappe.get_doc("TT Plan", self.plan)
		self.assertEqual([s.slot_index for s in p.slots], [0, 1, 2, 3, 4, 5])
		self.assertEqual(p.w_meeting, 100000)

	def test_preview_and_import(self):
		from timetable_app.api import data_io

		pv = data_io.preview_workbook(self.file.file_url)
		self.assertEqual(pv["errors"], 0)
		self.assertEqual(pv["sheets"]["Course_Plan"], 2)
		res = self._import()
		self.assertEqual(res["skipped"], [])
		self.assertEqual(res["counts"]["TT Section"], 2)
		self.assertEqual(frappe.db.get_value("TT Section", {"plan": self.plan, "course_code": "MA101"}, "section_key"), "MA101__Section_1")

	def test_old_and_new_column_names(self):
		"""Old workbooks (Sections, SI no, course_code, choice_type) and new ones (Course_Plan, Course_ID,
		Course_Title, Scheduling_Type, Scheduling_Count) import to the same records."""
		from timetable_app.api import data_io

		def load(content):
			f = frappe.get_doc({"doctype": "File", "file_name": "tt_names.xlsx", "content": content, "is_private": 1}).insert()
			try:
				self.assertEqual(data_io.preview_workbook(f.file_url)["missing_sheets"], [])
				res = data_io.import_workbook(self.plan, f.file_url)
			finally:
				frappe.delete_doc("File", f.name, force=1, ignore_permissions=True)
			self.assertEqual(res["skipped"], [])
			secs = frappe.get_all("TT Section", filters={"plan": self.plan}, fields=["course_code", "course_name", "category"], order_by="course_code")
			cats = frappe.get_all("TT Category", filters={"plan": self.plan}, fields=["category_id", "choice_type", "choice_count"], order_by="category_id")
			return secs, cats

		old = load(_workbook_bytes(extra_cols={"Sections": ["SI no"]}))
		new = load(_workbook_bytes(file_names=True))
		self.assertEqual(old, new)
		self.assertTrue(all(s.course_code and s.course_name for s in new[0]), new[0])

	def test_read_scheduling_columns(self):
		"""Scheduling_Type / Scheduling_Count and Course_ID / Course_Title are read as the internal names."""
		content = write_workbook({
			"Categories": (["Name", "ID", "Scheduling_Type", "Scheduling_Count"], [["Electives", "ELEC1", "GROUPED", 2]]),
			"Course_Plan": (["Course_ID", "section_number", "Course_Title", "category"], [["DEV101", 1, "Development Theory", "ELEC1"]]),
		})  # fmt: skip
		rows = read_workbook(content)
		self.assertEqual((rows["Categories"][0]["choice_type"], rows["Categories"][0]["choice_count"]), ("GROUPED", 2))
		self.assertEqual((rows["Sections"][0]["course_code"], rows["Sections"][0]["course_name"]), ("DEV101", "Development Theory"))

	def test_template_uses_new_names(self):
		from timetable_app.api import data_io

		data_io.download_template()
		sheets = read_workbook(frappe.local.response.filecontent)
		self.assertIn("Sections", sheets)  # read back through the Course_Plan alias
		import openpyxl, io

		wb = openpyxl.load_workbook(io.BytesIO(frappe.local.response.filecontent), read_only=True)
		self.assertIn("Course_Plan", wb.sheetnames)
		self.assertNotIn("Sections", wb.sheetnames)
		plan_head = [c.value for c in next(wb["Course_Plan"].iter_rows(max_row=1))]
		cat_head = [c.value for c in next(wb["Categories"].iter_rows(max_row=1))]
		wb.close()
		self.assertEqual(plan_head[:5], ["SI no", "Course_ID", "section_number", "Course_Title", "category"])
		self.assertIn("Scheduling_Type", cat_head)
		self.assertIn("Scheduling_Count", cat_head)
		self.assertEqual(sheets["Sections"][0]["course_code"], "DEV101")  # example row lines up with its column

	def test_nav_badges_and_search(self):
		from timetable_app.api import session

		self._import()
		ov = session.get_overview(self.plan)
		self.assertEqual(set(ov["badges"]), {"faculty_no_availability", "faculty_in_course_plan", "submitted", "hard_issues", "changes_pending", "requests_open"})
		self.assertEqual(ov["badges"]["submitted"], 0)
		self.assertEqual(session.search(self.plan, "M"), [])  # too short
		hits = session.search(self.plan, "MA101")
		self.assertTrue(any(h["kind"] == "Course" and h["route"] == "Sections" and h["q"] == "MA101" for h in hits), hits)
		# a user without a timetable role cannot search a plan
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				session.search(self.plan, "MA101")
		finally:
			frappe.set_user("Administrator")

	def test_scheduler_writes_are_post_only(self):
		from timetable_app.api import scheduler

		for fn in (scheduler.generate, scheduler.check_readiness, scheduler.cancel, scheduler.rerun_checks):
			self.assertEqual(tuple(frappe.allowed_http_methods_for_whitelisted_func[fn]), ("POST",), fn.__name__)
		self._import()
		with mock.patch.object(frappe, "enqueue") as enqueue:
			v = scheduler.generate(self.plan, time_limit=1)
		kwargs = enqueue.call_args.kwargs
		self.assertTrue(kwargs["enqueue_after_commit"])  # no manual commit: queued when the request commits
		self.assertEqual(frappe.db.get_value("TT Version", v, "job_id"), kwargs["job_id"])
		self.assertTrue(kwargs["job_id"].endswith(f"tt_generate||{v}"))  # site-namespaced, ":" becomes "|"

	def test_progress_goes_to_the_version_room(self):
		from timetable_app.api import scheduler

		with mock.patch.object(frappe, "publish_realtime") as publish:
			v = self._generate()
		calls = [c for c in publish.call_args_list if c.args and c.args[0] == scheduler.PROGRESS_EVENT]
		self.assertTrue(calls)
		for c in calls:
			self.assertEqual((c.kwargs.get("doctype"), c.kwargs.get("docname")), ("TT Version", v))
			self.assertIsNone(c.kwargs.get("room"))  # never the site-wide room
		stages = [c.args[1].get("stage") for c in calls]
		self.assertIn("checking", stages)  # the saved timetable is re-checked as its own step
		self.assertTrue(any(c.args[1].get("model", {}).get("variables") for c in calls))  # model size is reported

	def test_preferences_switched_off(self):
		import json

		p = frappe.get_doc("TT Plan", self.plan)
		p.preferences_off = "layout, Faculty_Rest"
		p.save()
		self.assertEqual(p.preferences_off, "faculty_rest,layout")  # known keys, in rule order
		self.assertEqual(p.w_faculty_rest, 100000)  # the weight is kept for when it is switched back on
		p.preferences_off = "faculty_rest,nonsense"
		self.assertRaises(frappe.ValidationError, p.save)
		frappe.db.set_value("TT Plan", self.plan, "preferences_off", "faculty_rest,meeting")
		v = frappe.get_doc("TT Version", self._generate())
		cfg = json.loads(v.weights)
		self.assertEqual((cfg["faculty_rest"], cfg["meeting"], cfg["balance"]), (0, 0, 100000))
		self.assertEqual(cfg["preferences_off"], ["faculty_rest", "meeting"])
		rules = {x["rule"] for x in json.loads(v.violations or "[]")}
		self.assertFalse(rules & {"faculty_rest", "meeting"})

	def test_faculty_shown_only_from_course_plan(self):
		from timetable_app.api import session
		from timetable_app.api.common import course_plan_faculty

		self._import()
		on_courses = course_plan_faculty(self.plan)
		self.assertTrue(on_courses)
		frappe.get_doc({"doctype": "TT Faculty", "plan": self.plan, "faculty_id": "idle.person@example.edu", "faculty_name": "Idle Person"}).insert()
		self.assertNotIn("idle.person@example.edu", course_plan_faculty(self.plan))
		badges = session.get_overview(self.plan)["badges"]
		self.assertEqual(badges["faculty_in_course_plan"], len(on_courses))
		self.assertEqual(badges["faculty_no_availability"], 0)  # the idle person has no availability but is not counted
		self.assertFalse([h for h in session.search(self.plan, "Idle Person") if h["kind"] == "Faculty"])

	def test_dashboard(self):
		from timetable_app.api import session

		self._generate()
		d = session.get_dashboard(self.plan)
		self.assertEqual(d["cohorts"], 2)
		self.assertEqual(d["sessions"], 4)
		self.assertTrue(d["active"] and d["active"]["entries_count"] > 0)
		self.assertEqual(len(d["trend"]), 1)
		self.assertTrue(d["room_use"] and all(0 < r["pct"] <= 100 for r in d["room_use"]), d["room_use"])
		self.assertTrue(any(a["message"].startswith("Course ") for a in d["activity"]))
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				session.get_dashboard(self.plan)
		finally:
			frappe.set_user("Administrator")

	def test_readiness_sets_ready(self):
		from timetable_app.api import scheduler

		self._import()
		r = scheduler.check_readiness(self.plan)
		self.assertTrue(r["ok"], r["issues"])
		self.assertEqual(frappe.db.get_value("TT Plan", self.plan, "status"), "Ready")

	def test_validation_rejects_bad_data(self):
		self._import()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "TT Room", "plan": self.plan, "room_id": "X1", "room_type": "CLASSROOM", "capacity": 0}).insert()
		with self.assertRaises(frappe.DuplicateEntryError):
			frappe.get_doc({"doctype": "TT Room", "plan": self.plan, "room_id": "R1", "room_type": "CLASSROOM", "capacity": 10}).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "TT Section", "plan": self.plan, "course_code": "Z1", "category": "CORE"}).insert()

	def test_generate_review_and_checks(self):
		from timetable_app.api import review

		v = self._generate()
		doc = frappe.get_doc("TT Version", v)
		self.assertEqual(doc.run_status, "Completed", doc.error)
		self.assertEqual(doc.entries_count, 4)
		self.assertEqual(doc.hard_issues, 0)
		self.assertTrue(review.get_version(v)["editable"])
		entries = review.get_entries(v)["entries"]
		self.assertEqual(len(entries), 4)

	def test_generate_one_programme(self):
		from timetable_app.api import review, scheduler

		self._import()
		self.assertEqual({p["program_id"]: p["sections"] for p in scheduler.list_programmes(self.plan)}, {"MA": 1, "UG": 1})
		with mock.patch.object(frappe, "enqueue", side_effect=_run_now):
			v = scheduler.generate(self.plan, label="MA only", time_limit=1, programme="ma")
		doc = frappe.get_doc("TT Version", v)
		self.assertEqual((doc.run_status, doc.programme, doc.keep_from), ("Completed", "MA", None), doc.error)
		self.assertEqual({e["course_code"] for e in review.get_entries(v)["entries"]}, {"MA101"})
		with self.assertRaises(frappe.ValidationError):  # a draft of one programme is not a term timetable
			review.submit_version(v)

	def test_regenerate_one_programme_keeps_the_others(self):
		from timetable_app.api import review, scheduler

		full = self._generate()
		where = lambda v, code: sorted((e["day_index"], e["slot_index"], e["room_id"]) for e in review.get_entries(v)["entries"] if e["course_code"] == code)  # noqa: E731
		with mock.patch.object(frappe, "enqueue", side_effect=_run_now):
			v = scheduler.generate(self.plan, label="MA again", time_limit=1, programme="MA", keep_from=full)
		doc = frappe.get_doc("TT Version", v)
		self.assertEqual((doc.run_status, doc.entries_count, doc.hard_issues, doc.keep_from), ("Completed", 4, 0, full), doc.error)
		self.assertEqual(where(v, "UG101"), where(full, "UG101"))
		review.submit_version(v)  # complete timetable: can go for approval

	def test_no_timetable_found_reports_why(self):
		"""An infeasible run ends as Failed with a readable reason (it used to fail saving an empty objective)."""
		from timetable_app.api import scheduler

		self._import()
		# both programmes share the only room and may start only in slot 1 of the week, in overlapping terms
		frappe.db.set_value("TT Section", {"plan": self.plan}, {"theory_durations": "1", "allowed_slots": "1"})
		with mock.patch.object(frappe, "enqueue", side_effect=_run_now):
			v = scheduler.generate(self.plan, label="Impossible", time_limit=1)
		doc = frappe.get_doc("TT Version", v)
		self.assertEqual((doc.run_status, doc.solver_status), ("Failed", "INFEASIBLE"), doc.error)
		self.assertTrue(doc.error.startswith("No timetable can satisfy all hard constraints"), doc.error)

	def test_programme_scope_is_validated(self):
		from timetable_app.api import scheduler

		full = self._generate()
		for kwargs in ({"keep_from": full}, {"programme": "NOPE"}):
			with self.assertRaises(frappe.ValidationError):
				scheduler.generate(self.plan, time_limit=1, **kwargs)

	def test_move_detects_clashes(self):
		from timetable_app.api import review

		v = self._generate()
		entries = review.get_entries(v)["entries"]
		a, b = entries[0], next(e for e in entries[1:] if e["section_key"] != entries[0]["section_key"])
		# moving A onto B's slot and room double-books the only room: refused without force
		r = review.move_entry(a["name"], b["day_index"], b["slot_index"], b["room_id"])
		self.assertFalse(r["saved"])
		self.assertIn("room_double_booked", {i["rule"] for i in r["issues"]})
		# a clean option is accepted
		opt = next(o for o in review.move_options(a["name"])["options"] if not o["issues"] and o["free_rooms"] and not o["current"])
		r = review.move_entry(a["name"], opt["day_index"], opt["slot_index"], opt["free_rooms"][0])
		self.assertTrue(r["saved"])
		# the generated version is kept as it was; the move went into a new "Manual edit of ..." version
		self.assertTrue(r["new_version"])
		self.assertEqual(frappe.db.get_value("TT Entry", a["name"], "is_manual"), 0)
		manual = frappe.db.get_value("TT Version", r["version"], ["source", "version_label", "approval_status"], as_dict=True)
		self.assertEqual((manual.source, manual.approval_status), ("Manual edit", "Draft"))
		self.assertTrue(manual.version_label.startswith("Manual edit of"))
		moved = frappe.db.get_value("TT Entry", {"version": r["version"], "session_key": a["session_key"]}, ["name", "is_manual", "day_index", "slot_index"], as_dict=True)
		self.assertEqual((moved.is_manual, moved.day_index, moved.slot_index), (1, opt["day_index"], opt["slot_index"]))
		self.assertEqual(frappe.db.count("TT Entry", {"version": r["version"]}), frappe.db.count("TT Entry", {"version": v}))
		# further moves on the manual version stay in it
		again = next(o for o in review.move_options(moved.name)["options"] if not o["issues"] and o["free_rooms"] and not o["current"])
		r2 = review.move_entry(moved.name, again["day_index"], again["slot_index"], again["free_rooms"][0])
		self.assertEqual((r2["saved"], r2["new_version"], r2["version"]), (True, False, r["version"]))

	def test_school_editors_move_their_own_school_only(self):
		from timetable_app.api import review, roles

		v = self._generate()
		entries = review.get_entries(v)["entries"]
		mine, other = entries[0], next(e for e in entries if e["section_key"] != entries[0]["section_key"])
		school = frappe.get_doc({"doctype": "TT School", "campus": "Test", "school_code": "ZS", "school_name": "ZS"}).insert().name
		frappe.db.set_value("TT Section", {"plan": self.plan, "section_key": mine["section_key"]}, "school", "ZS")
		frappe.db.set_value("TT Section", {"plan": self.plan, "section_key": other["section_key"]}, "school", "ZO")

		def person(key, access):
			user = frappe.get_doc({"doctype": "User", "email": f"{key}-{frappe.generate_hash(length=5)}@example.com", "first_name": key, "send_welcome_email": 0}).insert().name
			roles.save_person_access(user, roles=access)
			return user

		pc = person("pc", [{"role": "PC_RW", "schools": [school]}])
		viewer = person("viewer", [{"role": "Timetable Viewer"}])
		try:
			frappe.set_user(pc)
			self.assertTrue(review.get_version(v)["editable"])
			opt = next(o for o in review.move_options(mine["name"])["options"] if not o["issues"] and o["free_rooms"] and not o["current"])
			r = review.move_entry(mine["name"], opt["day_index"], opt["slot_index"], opt["free_rooms"][0])
			self.assertTrue(r["saved"] and r["new_version"])
			with self.assertRaises(frappe.PermissionError):
				review.move_entry(other["name"], opt["day_index"], opt["slot_index"])
			frappe.set_user(viewer)
			self.assertFalse(review.get_version(v)["editable"])
			with self.assertRaises(frappe.PermissionError):
				review.move_entry(mine["name"], opt["day_index"], opt["slot_index"])
		finally:
			frappe.set_user("Administrator")

	def test_reports_build(self):
		from timetable_app.api import reports

		v = self._generate()
		for key in reports.REPORTS:
			name, content = reports.build_report(v, key)
			self.assertTrue(name.endswith(".xlsx"))
			self.assertGreater(len(content), 1000, key)

	def test_approval_locks_and_reopens(self):
		from timetable_app.api import review

		v = self._generate()
		review.submit_version(v, "please review")
		review.approve_version(v, "ok")
		self.assertEqual(frappe.db.get_value("TT Plan", self.plan, ["status", "active_version"]), ("Finalised", v))
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "TT Room", "plan": self.plan, "room_id": "R9", "room_type": "CLASSROOM", "capacity": 10}).insert()
		review.reopen_plan(self.plan)
		self.assertEqual(frappe.db.get_value("TT Plan", self.plan, "status"), "Generated")

	def test_cancel_queued_and_copy(self):
		from timetable_app.api import review, scheduler

		v = self._generate()
		copy = review.copy_version(v, "copy")
		self.assertEqual(frappe.db.count("TT Entry", {"version": copy}), 4)
		with self.assertRaises(frappe.ValidationError):
			scheduler.cancel(copy)  # not running

	def test_export_round_trip(self):
		from timetable_app.api.common import plan_rows
		from timetable_app.engine.scenario_builder import ScenarioBuilder

		self._import()
		rows = plan_rows(self.plan)
		self.assertTrue(ScenarioBuilder(rows).build().ok)
		# the downloaded file uses the new names, keeps SI no, and reads back to the same data
		from timetable_app.api import data_io

		data_io.export_inputs(self.plan)
		back = read_workbook(frappe.local.response.filecontent)
		self.assertTrue(ScenarioBuilder(back).build().ok)
		self.assertEqual(sorted(r["course_code"] for r in back["Sections"]), sorted(r["course_code"] for r in rows["Sections"]))
		self.assertIn("SI no", back["Sections"][0])

	def test_session_and_overview(self):
		from timetable_app.api import session

		self._import()
		ov = session.get_overview(self.plan)
		self.assertEqual(ov["counts"]["TT Section"], 2)
		self.assertEqual(len(ov["steps"]), 8)
		self.assertIn(self.plan, [p.name for p in session.list_plans()])
		self.assertTrue(session.get_session()["is_manager"])

	# ------------------------------------------------------------------ week structure
	def _set_week(self, days, slots, regular_days=None):
		p = frappe.get_doc("TT Plan", self.plan)
		p.teaching_days = ",".join(days)
		p.regular_days = ",".join(regular_days or [d for d in days if d not in ("Sat", "Sun")])
		p.set("slots", slots)
		p.save()
		return p

	def test_week_change_remaps_saved_slots(self):
		self._import()
		sec = frappe.get_doc("TT Section", {"plan": self.plan, "course_code": "MA101"})
		sec.allowed_slots = "7,13"  # Tue slot 1, Wed slot 1
		sec.save()
		frappe.db.set_value("TT Faculty", {"plan": self.plan, "faculty_id": "a@x.edu"}, "mon", "1,2")
		old = frappe.get_doc("TT Plan", self.plan)
		rows = [{"name": r.name, "label": r.label, "regular": r.regular} for r in old.slots]
		# insert a new first slot and drop the last one; remove Saturday
		new_rows = [{"label": "Very early", "regular": 0}, *rows[:-1]]
		self._set_week(["Mon", "Tue", "Wed", "Thu", "Fri"], new_rows)
		from timetable_app.timetable_generator.utils import plan_week

		w = plan_week(self.plan)
		self.assertEqual((w.days, w.slots_per_day), (("Mon", "Tue", "Wed", "Thu", "Fri"), 6))
		# Tue slot 1 -> Tue slot 2 (=1*6+2), Wed slot 1 -> Wed slot 2 (=2*6+2)
		self.assertEqual(frappe.db.get_value("TT Section", sec.name, "allowed_slots"), "8,14")
		self.assertEqual(frappe.db.get_value("TT Faculty", {"plan": self.plan, "faculty_id": "a@x.edu"}, "mon"), "2,3")

	def test_slot_times_are_normalised(self):
		p = frappe.get_doc("TT Plan", self.plan)
		p.slots[0].start_time, p.slots[0].end_time = "6:30:", "8:00"
		p.save()
		p.reload()
		self.assertEqual((str(p.slots[0].start_time), str(p.slots[0].end_time)), ("6:30:00", "8:00:00"))
		p.slots[0].end_time = "6:00"
		with self.assertRaises(frappe.ValidationError):
			p.save()

	def test_week_change_blocked_with_versions(self):
		self._generate()
		old = frappe.get_doc("TT Plan", self.plan)
		rows = [{"name": r.name, "label": r.label, "regular": r.regular} for r in old.slots]
		with self.assertRaises(frappe.ValidationError):  # inserting a slot at the start moves every session
			self._set_week(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], [{"label": "Dawn", "regular": 0}, *rows])
		with self.assertRaises(frappe.ValidationError):  # removing a day
			self._set_week(["Mon", "Tue", "Wed", "Thu", "Fri"], rows)

	def test_append_slot_keeps_versions_valid(self):
		import json

		from timetable_app.api import data_io, review, scheduler

		v = self._generate()
		before = review.get_entries(v)["entries"]
		hint_before = json.loads(frappe.db.get_value("TT Version", v, "hint"))
		week = data_io.add_time_slot(self.plan, "Late evening", "21:00", "22:00", 0)
		self.assertEqual(week["slots_per_day"], 7)
		self.assertEqual(frappe.get_doc("TT Plan", self.plan).slots[-1].label, "Late evening")
		# sessions keep their day and slot; absolute numbers are re-based on 7 slots a day
		after = {e["name"]: e for e in review.get_entries(v)["entries"]}
		for e in before:
			self.assertEqual((after[e["name"]]["day_index"], after[e["name"]]["slot_index"]), (e["day_index"], e["slot_index"]))
			self.assertTrue(all(x // 7 == old // 6 and x % 7 == old % 6 for x, old in zip(after[e["name"]]["allowed_starts"], e["allowed_starts"])))
		hint_after = json.loads(frappe.db.get_value("TT Version", v, "hint"))
		self.assertEqual({k: (x // 7, x % 7) for k, x in hint_after.items()}, {k: (x // 6, x % 6) for k, x in hint_before.items()})
		self.assertEqual(scheduler.rerun_checks(v), [])
		with self.assertRaises(frappe.ValidationError):
			data_io.add_time_slot(self.plan, "late EVENING")  # names must be unique

	def test_generate_with_custom_week(self):
		from timetable_app.api import review

		self._import()
		old = frappe.get_doc("TT Plan", self.plan)
		rows = [{"name": r.name, "label": r.label, "regular": r.regular} for r in old.slots]
		self._set_week(["Mon", "Tue", "Wed", "Thu", "Fri"], [*rows, {"label": "Slot 6", "regular": 1}, {"label": "Slot 7", "regular": 0}])
		for f in frappe.get_all("TT Faculty", filters={"plan": self.plan}, pluck="name"):
			frappe.db.set_value("TT Faculty", f, {d: "ALL" for d in ("mon", "tue", "wed", "thu", "fri")})
		v = self._generate()
		doc = frappe.get_doc("TT Version", v)
		self.assertEqual(doc.run_status, "Completed", doc.error)
		self.assertEqual(doc.hard_issues, 0)
		data = review.get_version(v)
		self.assertEqual(data["week"]["slots_per_day"], 8)
		self.assertTrue(all(e["slot_index"] < 8 and e["day_index"] < 5 for e in review.get_entries(v)["entries"]))

	# ------------------------------------------------------------------ faculty from the course list
	def test_section_creates_missing_faculty(self):
		self._import()
		frappe.get_doc({"doctype": "TT Section", "plan": self.plan, "course_code": "NEW1", "category": "CORE", "theory_durations": "1",
						"required_room_capacity": 20, "faculty_ids": "juhi.tyagi@x.edu, a@x.edu", "program_ids": "MA"}).insert()  # fmt: skip
		fac = frappe.get_doc("TT Faculty", {"plan": self.plan, "faculty_id": "juhi.tyagi@x.edu"})
		self.assertEqual(fac.faculty_name, "Juhi Tyagi")
		self.assertEqual([fac.get(d) for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")], ["ALL"] * 6 + ["NONE"])
		self.assertEqual(fac.program_ids, "MA")
		self.assertEqual(frappe.db.count("TT Faculty", {"plan": self.plan, "faculty_id": "a@x.edu"}), 1)  # existing one untouched

	def test_import_creates_faculty_named_only_in_sections(self):
		from timetable_app.api import data_io, scheduler
		from timetable_app.tests.test_engine import rows

		data = rows()
		data["Faculty"] = data["Faculty"][:1]  # b@x.edu only appears in Sections
		content = write_workbook({n: (cols, [[r.get(c) for c in cols] for r in data.get(n, [])]) for n, cols in INPUT_SHEETS.items()})
		f = frappe.get_doc({"doctype": "File", "file_name": "tt_test2.xlsx", "content": content, "is_private": 1}).insert()
		try:
			res = data_io.import_workbook(self.plan, f.file_url)
			self.assertEqual(res["counts"].get("TT Faculty (added from sections)"), 1)
			self.assertTrue(frappe.db.exists("TT Faculty", {"plan": self.plan, "faculty_id": "b@x.edu"}))
			self.assertTrue(scheduler.check_readiness(self.plan)["ok"])
		finally:
			frappe.delete_doc("File", f.name, force=1, ignore_permissions=True)



if __name__ == "__main__":
	unittest.main()
