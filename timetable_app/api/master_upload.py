"""Excel upload of campus master data (Schools, Programmes, Cohorts, Rooms, Faculty, Slots).

One workbook, one sheet per list. Rows are matched to existing records by their code within the campus:
new codes are added, existing ones are updated (empty cells leave the stored value as it is).
Nothing is deleted. ``preview`` checks the file without saving; ``import_file`` saves the valid rows.
"""

from __future__ import annotations

import io
from datetime import datetime, time, timedelta

import frappe
import openpyxl
from frappe import _

from timetable_app.api.master_data import _check_campus
from timetable_app.engine.scenario_builder import text
from timetable_app.engine.workbook import write_workbook

MAX_ROWS = 5000
MAX_ERRORS = 300

# key, DocType, sheet names (first is the template name), code field, columns {field: [header aliases]}, field types.
# Link columns hold the other list's code: {field: (list key, column header)}.
SPECS = [
	{
		"key": "schools", "doctype": "TT School", "sheets": ["Schools"], "code": "school_code",
		"columns": {"school_code": ["school_code", "code"], "school_name": ["school_name", "name"], "disabled": ["disabled"]},
		"types": {"disabled": "check"}, "links": {},
	},
	{
		"key": "programmes", "doctype": "TT Programme Master", "sheets": ["Programmes", "Programs"], "code": "program_id",
		"columns": {"program_id": ["program_id"], "program_name": ["program_name"], "school": ["school_code", "school"],
					"level": ["level"], "disabled": ["disabled"]},
		"types": {"disabled": "check", "level": ("UG", "PG", "Other")}, "links": {"school": "schools"},
	},
	{
		"key": "cohorts", "doctype": "TT Cohort", "sheets": ["Cohorts"], "code": "cohort_id",
		"columns": {"cohort_id": ["cohort_id", "cohort"], "programme": ["program_id", "programme"], "intake_year": ["intake_year"],
					"students": ["students"], "disabled": ["disabled"]},
		"types": {"intake_year": "int", "students": "int", "disabled": "check"}, "links": {"programme": "programmes"},
	},
	{
		"key": "rooms", "doctype": "TT Room Master", "sheets": ["Rooms", "Classrooms"], "code": "room_id",
		"columns": {"room_id": ["room_id", "id"], "room_name": ["room_name", "name"], "building": ["building"],
					"room_type": ["room_type", "type"], "capacity": ["capacity", "classroom_capacity"], "lab_type": ["lab_type"],
					"layouts": ["layouts", "room_layout"], "disabled": ["disabled"]},
		"types": {"capacity": "int", "room_type": ("CLASSROOM", "LAB", "EITHER"), "disabled": "check"}, "links": {},
	},
	{
		"key": "faculty", "doctype": "TT Faculty Master", "sheets": ["Faculty"], "code": "faculty_id",
		"columns": {"faculty_id": ["faculty_id", "id", "email"], "faculty_name": ["faculty_name", "name"],
					"school": ["school_code", "school"], "department": ["department"], "evening": ["evening", "evening?"],
					"disabled": ["disabled"]},
		"types": {"faculty_id": "email", "evening": "check", "disabled": "check"}, "links": {"school": "schools"},
	},
	{
		"key": "slots", "doctype": "TT Time Slot", "sheets": ["Slots", "Time Slots"], "code": "slot_index",
		"columns": {"slot_index": ["slot_index", "slot"], "label": ["label"], "start_time": ["start_time", "starts"],
					"end_time": ["end_time", "ends"], "regular": ["regular"]},
		"types": {"slot_index": "int", "start_time": "time", "end_time": "time", "regular": "check"}, "links": {},
	},
]  # fmt: skip
LINK_CODE = {"schools": "school_code", "programmes": "program_id"}
EXAMPLES = {
	"schools": [["SOD", "School of Development", 0]],
	"programmes": [["MADEV", "MA Development", "SOD", "PG", 0]],
	"cohorts": [["MADEV26", "MADEV", 2026, 40, 0]],
	"rooms": [["B3-1-08", "Hampi 108", "Hampi", "CLASSROOM", 50, "", "U-SHAPE", 0]],
	"faculty": [["jane.doe@apu.edu.in", "Jane Doe", "SOD", "Development", 0, 0]],
	"slots": [[1, "Slot 1", "08:30", "10:30", 1]],
}


def _headers(spec) -> list[str]:
	return [aliases[0] for aliases in spec["columns"].values()]


# --------------------------------------------------------------------------- reading


def _read_upload(file_url: str) -> dict[str, list[dict]]:
	name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not name:
		frappe.throw(_("Uploaded file not found."))
	f = frappe.get_doc("File", name)
	f.check_permission("read")
	if not (f.file_name or "").lower().endswith((".xlsx", ".xlsm")):
		frappe.throw(_("Upload an Excel .xlsx file."))
	wb = openpyxl.load_workbook(io.BytesIO(f.get_content()), read_only=True, data_only=True)
	try:
		out = {}
		for ws in wb.worksheets:
			rows = ws.iter_rows(values_only=True)
			header = [text(h).lower() for h in next(rows, None) or []]
			data = []
			for n, values in enumerate(rows, start=2):
				row = {k: v for k, v in zip(header, values) if k}
				if any(text(v) for v in row.values()):
					data.append((n, row))
				if len(data) > MAX_ROWS:
					frappe.throw(_("Sheet {0} has more than {1} rows.").format(ws.title, MAX_ROWS))
			out[ws.title.strip().lower()] = data
		return out
	finally:
		wb.close()


def _time(v) -> str:
	if isinstance(v, (time, datetime)):
		return v.strftime("%H:%M")
	if isinstance(v, timedelta):
		m = int(v.total_seconds() // 60)
		return f"{m // 60:02d}:{m % 60:02d}"
	if isinstance(v, float) and 0 <= v < 1:  # Excel time as a fraction of a day
		m = round(v * 24 * 60)
		return f"{m // 60:02d}:{m % 60:02d}"
	s = text(v)
	parts = s.split(":")
	h, m = int(parts[0]), int(parts[1])  # ValueError / IndexError on bad input
	if not (0 <= h < 24 and 0 <= m < 60):
		raise ValueError(s)
	return f"{h:02d}:{m:02d}"


def _value(kind, raw):
	"""Clean one cell; raises ValueError with a readable message."""
	if kind == "int":
		s = text(raw)
		if not s:
			return None
		try:
			return int(float(s))
		except ValueError:
			raise ValueError(_("'{0}' is not a whole number").format(s)) from None
	if kind == "check":
		s = text(raw).lower()
		return None if s == "" else (1 if s in ("1", "yes", "y", "true") else 0)
	if kind == "time":
		if text(raw) == "":
			return None
		try:
			return _time(raw)
		except (ValueError, IndexError):
			raise ValueError(_("'{0}' is not a time like 09:30").format(text(raw))) from None
	if kind == "email":
		s = text(raw).lower()
		if s and "@" not in s:
			raise ValueError(_("'{0}' is not an email address").format(s))
		return s
	if isinstance(kind, tuple):
		s = text(raw)
		match = next((k for k in kind if k.lower() == s.lower()), None)
		if s and not match:
			raise ValueError(_("'{0}' must be one of {1}").format(s, ", ".join(kind)))
		return match or ""
	return text(raw)


# --------------------------------------------------------------------------- checking


def _check(campus: str, sheets: dict) -> dict:
	"""Validate every sheet without saving. Returns {key: {...}} with the rows to create / update."""
	result, errors = {}, []
	codes_in_file: dict[str, set] = {}
	# codes already in Master Data, for checking links (school_code, program_id)
	stored = {t: set(frappe.get_all(SPECS_BY_KEY[t]["doctype"], filters={"campus": campus}, pluck=f, limit_page_length=0)) for t, f in LINK_CODE.items()}
	for spec in SPECS:
		key, dt, code_field = spec["key"], spec["doctype"], spec["code"]
		sheet = next((s for s in spec["sheets"] if s.lower() in sheets), None)
		info = {"sheet": sheet or spec["sheets"][0], "found": bool(sheet), "rows": [], "create": 0, "update": 0, "errors": 0}
		result[key] = info
		if not sheet:
			continue
		existing = {str(c) for c in frappe.get_all(dt, filters={"campus": campus}, pluck=code_field, limit_page_length=0)}
		seen = set()
		for n, row in sheets[sheet.lower()]:
			values, problems = {}, []
			for field, aliases in spec["columns"].items():
				present = next((a for a in aliases if a in row), None)
				if present is None:
					continue
				try:
					values[field] = _value(spec["types"].get(field, "text"), row[present])
				except ValueError as e:
					problems.append(f"{aliases[0]}: {e}")
			code = values.get(code_field)
			if key in ("schools", "programmes", "cohorts") and code:
				code = values[code_field] = str(code).upper()
			if code in (None, ""):
				problems.append(_("{0} is empty").format(spec["columns"][code_field][0]))
			elif str(code) in seen:
				problems.append(_("{0} appears more than once in the sheet").format(code))
			for field, target in spec["links"].items():
				link = (values.get(field) or "").upper()
				values[field] = link
				if link and link not in codes_in_file.get(target, set()) and link not in stored[target]:
					problems.append(_("{0} '{1}' is not in Master Data or this file").format(spec["columns"][field][0], link))
			if problems:
				info["errors"] += 1
				if len(errors) < MAX_ERRORS:
					errors.append({"sheet": info["sheet"], "row": n, "code": str(code or ""), "message": "; ".join(problems)})
				continue
			seen.add(str(code))
			action = "update" if str(code) in existing else "create"
			info[action] += 1
			info["rows"].append({"row": n, "code": code, "action": action, "values": values})
		codes_in_file[key] = {str(c) for c in seen}
	return {"lists": result, "errors": errors}


SPECS_BY_KEY = {s["key"]: s for s in SPECS}


def _public(checked: dict) -> dict:
	"""Summary for the browser: counts per list and the error rows (not the row values)."""
	return {
		"lists": {k: {f: v[f] for f in ("sheet", "found", "create", "update", "errors")} for k, v in checked["lists"].items()},
		"errors": checked["errors"],
		"total_errors": sum(v["errors"] for v in checked["lists"].values()),
	}


def _require_write():
	for spec in SPECS:
		if not (frappe.has_permission(spec["doctype"], "create") and frappe.has_permission(spec["doctype"], "write")):
			frappe.throw(_("You do not have permission to change {0} records.").format(spec["doctype"]), frappe.PermissionError)


# --------------------------------------------------------------------------- endpoints


@frappe.whitelist(methods=["GET"])
def preview(campus: str, file_url: str) -> dict:
	_check_campus(campus)
	_require_write()
	checked = _check(campus, _read_upload(file_url))
	if not any(v["found"] for v in checked["lists"].values()):
		frappe.throw(_("No master data sheets found. Use the sheet names {0}.").format(", ".join(s["sheets"][0] for s in SPECS)))
	return _public(checked)


@frappe.whitelist(methods=["POST"])
def import_file(campus: str, file_url: str) -> dict:
	"""Add new and update existing master records. Rows with problems are skipped and reported."""
	_check_campus(campus)
	_require_write()
	checked = _check(campus, _read_upload(file_url))
	created = dict.fromkeys(SPECS_BY_KEY, 0)
	updated = dict.fromkeys(SPECS_BY_KEY, 0)
	errors = list(checked["errors"])
	names: dict[str, dict[str, str]] = {}
	for spec in SPECS:
		key, dt, code_field = spec["key"], spec["doctype"], spec["code"]
		for item in checked["lists"][key]["rows"]:
			values = dict(item["values"])
			for field, target in spec["links"].items():
				if values.get(field):
					values[field] = names.get(target, {}).get(values[field]) or frappe.db.get_value(
						SPECS_BY_KEY[target]["doctype"], {"campus": campus, LINK_CODE[target]: values[field]}, "name"
					)
			frappe.db.savepoint("tt_master_row")
			try:
				if item["action"] == "update":
					doc = frappe.get_doc(dt, frappe.db.get_value(dt, {"campus": campus, code_field: item["code"]}, "name"))
					# empty cells keep what is stored
					doc.update({k: v for k, v in values.items() if v not in (None, "")})
					doc.save()
					updated[key] += 1
				else:
					doc = frappe.get_doc({"doctype": dt, "campus": campus, **{k: v for k, v in values.items() if v is not None}}).insert()
					created[key] += 1
				if key in LINK_CODE:
					names.setdefault(key, {})[str(item["code"])] = doc.name
			except frappe.ValidationError as e:
				frappe.db.rollback(save_point="tt_master_row")
				frappe.clear_last_message()
				errors.append({"sheet": checked["lists"][key]["sheet"], "row": item["row"], "code": str(item["code"]),
							   "message": frappe.utils.strip_html(str(e))})  # fmt: skip
	return {"created": created, "updated": updated, "errors": errors[:MAX_ERRORS], "total_errors": len(errors)}


@frappe.whitelist(methods=["GET"])
def download_template(campus: str | None = None):
	"""Master data workbook: an example row per sheet, or the campus's current data when ``campus`` is given."""
	sheets = {}
	if campus:
		_check_campus(campus)
		link_codes = {
			"schools": dict(frappe.get_all("TT School", filters={"campus": campus}, fields=["name", "school_code"], as_list=True)),
			"programmes": dict(frappe.get_all("TT Programme Master", filters={"campus": campus}, fields=["name", "program_id"], as_list=True)),
		}  # fmt: skip
	for spec in SPECS:
		header = _headers(spec)
		if not campus:
			sheets[spec["sheets"][0]] = (header, EXAMPLES[spec["key"]])
			continue
		fields = list(spec["columns"])
		rows = []
		for r in frappe.get_list(spec["doctype"], filters={"campus": campus}, fields=fields, order_by=f"{spec['code']} asc", limit_page_length=0):
			for field, target in spec["links"].items():
				r[field] = link_codes[target].get(r[field], "")
			for f in fields:
				if spec["types"].get(f) == "time" and r[f] is not None:
					r[f] = _time(r[f])
			rows.append([r[f] for f in fields])
		sheets[spec["sheets"][0]] = (header, rows)
	frappe.local.response.filename = f"master_data_{frappe.scrub(campus)}.xlsx" if campus else "master_data_template.xlsx"
	frappe.local.response.filecontent = write_workbook(sheets)
	frappe.local.response.type = "binary"
