"""School-scoped editing: school-role holders view every school but change only their own school's records.

Who is limited: a person holding a school role (<SCHOOL>_PO_RO / _PO_RW / _PC_RO / _PC_RW) and no programme-office
role. They may create, change or delete a school-tagged record only when it belongs to a school for which they hold
an _RW role. Programme-office users (Timetable Manager, System Manager) and people without school roles are not
limited; for them, and for shared records (rooms, terms, plan settings, versions, master rooms and slots) the role
permission table alone decides.

Which school a record belongs to:
  TT Section, TT Programme             -> its school field
  TT Category                          -> the schools of the plan's sections that use the category (none if unused)
  TT Meeting                           -> the schools of its programmes
  TT Faculty                           -> the schools of its programmes (any one of them is enough)
  TT Programme Master, TT Cohort,
  TT Faculty Master                    -> the school_code of its School link

Enforced in doc_events (validate, on_trash) so it holds for the app, Desk and the REST API alike, and the person
gets a message naming the schools.
"""

from __future__ import annotations

import frappe
from frappe import _

from timetable_app.engine.scenario_builder import split_list

# Hardcoded on purpose: the programme office edits every school; this boundary is what the permission table cannot express.
UNSCOPED_ROLES = {"Timetable Manager", "System Manager"}
GROUPS = ("PO", "PC")
SCOPED_DOCTYPES = (
	"TT Section", "TT Programme", "TT Category", "TT Meeting", "TT Faculty", "TT Programme Master", "TT Cohort", "TT Faculty Master",
)  # fmt: skip


def _school_codes() -> set[str]:
	return {(c or "").strip().upper() for c in frappe.get_all("TT School", pluck="school_code")} - {""}


def school_access(user: str | None = None) -> dict | None:
	"""None when the user is not school-limited, else {"view": [...], "edit": [...]} school codes from their roles."""
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or roles & UNSCOPED_ROLES:
		return None
	codes = _school_codes()
	view, edit = set(), set()
	for role in roles:
		code, sep, rest = role.rpartition("_")  # <SCHOOL>_<PO|PC>_<RO|RW>
		code, _sep, group = code.rpartition("_")
		if not (sep and _sep) or group not in GROUPS or rest not in ("RO", "RW") or code.upper() not in codes:
			continue
		view.add(code.upper())
		if rest == "RW":
			edit.add(code.upper())
	if not view:
		return None
	return {"view": sorted(view), "edit": sorted(edit)}


def _programme_schools(plan: str, programme_ids: list[str]) -> set[str]:
	if not plan or not programme_ids:
		return set()
	rows = frappe.get_all(
		"TT Programme", filters={"plan": plan, "program_id": ("in", programme_ids)}, pluck="school"
	)
	return {(s or "").strip().upper() for s in rows} - {""}


def record_schools(doctype: str, values) -> tuple[set[str], bool]:
	"""(schools, any_of) for a record. any_of: one matching school is enough (faculty teach across schools)."""
	get = values.get
	if doctype in ("TT Section", "TT Programme"):
		return {(get("school") or "").strip().upper()} - {""}, False
	if doctype in ("TT Programme Master", "TT Cohort", "TT Faculty Master"):
		code = frappe.db.get_value("TT School", get("school"), "school_code") if get("school") else None
		return {(code or "").strip().upper()} - {""}, False
	if doctype == "TT Category":
		if not get("category_id"):
			return set(), False
		rows = frappe.get_all(
			"TT Section",
			filters={"plan": get("plan"), "category": get("category_id")},
			pluck="school",
			distinct=True,
		)
		return {(s or "").strip().upper() for s in rows} - {""}, False
	if doctype == "TT Meeting":
		return _programme_schools(get("plan"), split_list(get("program_id"))), False
	if doctype == "TT Faculty":
		return _programme_schools(get("plan"), split_list(get("program_ids"))), True
	return set(), False


def _allowed(doctype: str, values, edit: set[str]) -> bool:
	schools, any_of = record_schools(doctype, values)
	if doctype == "TT Category" and not schools:
		return True  # not used by any course yet: any school may set it up; it is checked again once courses use it
	if not schools:
		return False  # no school: only the programme office may change it
	return bool(schools & edit) if any_of else schools <= edit


def _deny(doctype: str, values, access: dict, action: str):
	schools, _any = record_schools(doctype, values)
	theirs = ", ".join(sorted(schools)) or _("no school")
	mine = ", ".join(access["edit"]) or _("none")
	frappe.throw(
		_("You can only {0} records of your own school. This {1} belongs to {2}; you can edit: {3}.").format(
			action, _(doctype.removeprefix("TT ")), theirs, mine
		),
		frappe.PermissionError,
		title=_("Not your school"),
	)


def validate(doc, method=None):
	if doc.doctype not in SCOPED_DOCTYPES or doc.flags.tt_system or frappe.flags.in_install or frappe.flags.in_migrate:
		return
	access = school_access()
	if access is None:
		return
	edit = set(access["edit"])
	before = None if doc.is_new() else doc.get_doc_before_save()
	if before is not None and not _allowed(doc.doctype, before, edit):
		_deny(doc.doctype, before, access, _("change"))
	if not _allowed(doc.doctype, doc, edit):
		_deny(doc.doctype, doc, access, _("create") if doc.is_new() else _("change"))


def on_trash(doc, method=None):
	if doc.doctype not in SCOPED_DOCTYPES:
		return
	access = school_access()
	if access is not None and not _allowed(doc.doctype, doc, set(access["edit"])):
		_deny(doc.doctype, doc, access, _("delete"))
