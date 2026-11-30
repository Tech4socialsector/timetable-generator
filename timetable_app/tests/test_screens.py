"""Timetable checks, What-if, Term calendar, My timetable (.ics), Change requests and Activity.

    cd <bench>/sites
    TT_TEST_SITE=timetable.local ../env/bin/python -m unittest timetable_app.tests.test_screens
"""

import unittest

import frappe

from timetable_app.tests import test_integration as ti


class Screens(unittest.TestCase):
	# same plan set-up, workbook import and generation as the integration tests
	setUp = ti.TimetableIntegration.setUp
	tearDown = ti.TimetableIntegration.tearDown
	_import = ti.TimetableIntegration._import
	_generate = ti.TimetableIntegration._generate

	@classmethod
	def setUpClass(cls):
		cls._own_connection = ti._connect()
		frappe.set_user("Administrator")
		from timetable_app.setup import ensure_roles

		ensure_roles()

	@classmethod
	def tearDownClass(cls):
		if cls._own_connection:
			frappe.destroy()

	def _entries(self, v):
		from timetable_app.api.common import entry_dicts

		return entry_dicts(v)

	def test_checks_heatmap_and_unplaced(self):
		from timetable_app.api import timetable_checks

		v = self._generate()
		self.assertEqual(timetable_checks.get_versions(self.plan)["default"], v)
		c = timetable_checks.get_checks(v)
		self.assertEqual(sum(cell["sessions"] for day in c["heat"] for cell in day), sum(int(e["duration"] or 1) for e in self._entries(v)))
		self.assertEqual(c["unplaced"], [])
		frappe.get_doc({"doctype": "TT Section", "plan": self.plan, "course_code": "NEW1", "theory_durations": "1,1"}).insert()
		[u] = timetable_checks.get_checks(v)["unplaced"]
		self.assertEqual((u["course_code"], u["missing"]), ("NEW1", 2))
		self.assertIn("after this version", u["reason"])

	def test_what_if_does_not_save(self):
		from timetable_app.api import timetable_checks

		v = self._generate()
		a, b = self._entries(v)[:2]
		res = timetable_checks.simulate(v, [{"entry": a["name"], "day_index": b["day_index"], "slot_index": b["slot_index"], "room_id": b["room_id"]}])
		self.assertEqual(res["moves"][0]["entry"], a["name"])
		self.assertGreaterEqual(res["after"], res["before"])
		self.assertEqual(frappe.db.get_value("TT Entry", a["name"], ["day_index", "slot_index"]), (a["day_index"], a["slot_index"]))
		self.assertRaises(frappe.ValidationError, timetable_checks.simulate, v, [{"entry": a["name"], "day_index": 99, "slot_index": 0}])

	def test_absence_and_room_closure(self):
		from timetable_app.api import timetable_checks

		v = self._generate()
		e = next(x for x in self._entries(v) if x["faculty_ids"] and x["room_id"])
		res = timetable_checks.try_absence(v, "faculty", e["faculty_ids"][0], day_index=e["day_index"])
		hit = next(a for a in res["affected"] if a["entry"] == e["name"])
		self.assertTrue(all(not o.startswith(f"{frappe.get_doc('TT Plan', self.plan).teaching_days.split(',')[e['day_index']]} ") for o in hit["options"]))
		res = timetable_checks.try_absence(v, "room", e["room_id"])  # closed all week
		self.assertIn(e["name"], [a["entry"] for a in res["affected"]])
		self.assertTrue(all(e["room_id"] not in a["options"] for a in res["affected"]))
		self.assertRaises(frappe.ValidationError, timetable_checks.try_absence, v, "faculty", e["faculty_ids"][0])  # day needed
		self.assertEqual(frappe.db.get_value("TT Entry", e["name"], "day_index"), e["day_index"])  # nothing saved

	def test_calendar_holidays_bookings_and_hours(self):
		from timetable_app.api import calendar

		v = self._generate()
		e = self._entries(v)[0]
		frappe.get_doc({"doctype": "TT Holiday", "plan": self.plan, "holiday_date": "2027-01-26", "description": "Republic Day"}).insert()
		self.assertRaises(frappe.ValidationError, frappe.get_doc({"doctype": "TT Holiday", "plan": self.plan, "holiday_date": "2028-01-01"}).insert)
		days = ["2027-01-18", "2027-01-19", "2027-01-20", "2027-01-21", "2027-01-22", "2027-01-23"]  # Mon..Sat of week 1
		frappe.get_doc({"doctype": "TT Room Booking", "plan": self.plan, "booking_date": days[e["day_index"]], "slot_index": e["slot_index"],
						"room_id": e["room_id"], "title": "Exam"}).insert()  # fmt: skip
		cal = calendar.get_calendar(self.plan)
		self.assertEqual(cal["version"], v)
		tue = next(d for d in cal["teaching_days"] if d["day"] == "Tue")
		self.assertEqual(tue["holidays"], 1)  # 26 Jan 2027 is a Tuesday
		self.assertTrue(cal["bookings"][0]["clashes"])
		self.assertTrue(all(c["total_hours"] > 0 for c in cal["courses"]))

	def test_ics_export(self):
		from timetable_app.api import calendar

		v = self._generate()
		e = self._entries(v)[0]
		calendar.download_ics(self.plan, "room", e["room_id"])
		body = frappe.local.response.filecontent.decode()
		self.assertTrue(body.startswith("BEGIN:VCALENDAR") and "BEGIN:VEVENT" in body and body.rstrip().endswith("END:VCALENDAR"))
		self.assertRaises(frappe.ValidationError, calendar.download_ics, self.plan, "nonsense", "x")
		self.assertEqual(calendar.get_my_context(self.plan)["version"], v)

	def test_change_request_flow(self):
		from timetable_app.api import change_requests

		v = self._generate()
		e = self._entries(v)[0]
		target = {"entry": e["name"], "day_index": (e["day_index"] + 1) % 5, "slot_index": e["slot_index"], "reason": "Faculty away"}
		self.assertRaises(frappe.ValidationError, change_requests.create_request, **target)  # draft versions are edited directly
		frappe.db.set_value("TT Version", v, "approval_status", "Approved")
		frappe.db.set_value("TT Plan", self.plan, "active_version", v)
		req = change_requests.create_request(**target)
		self.assertRaises(frappe.ValidationError, change_requests.create_request, **target)  # one open request per class
		self.assertEqual(change_requests.get_requests(self.plan)["open"], 1)
		res = change_requests.apply_request(req["name"], force=1)
		self.assertTrue(res["applied"])
		self.assertEqual(frappe.db.get_value("TT Entry", e["name"], "day_index"), target["day_index"])
		self.assertEqual(frappe.db.get_value("TT Change Request", req["name"], "status"), "Applied")
		self.assertRaises(frappe.ValidationError, change_requests.reject_request, req["name"], "late")

	def test_activity(self):
		from timetable_app.api import activity

		self._generate()
		kinds = {i["kind"] for i in activity.get_activity(self.plan)["items"]}
		self.assertTrue({"Course", "Version"} <= kinds, kinds)
