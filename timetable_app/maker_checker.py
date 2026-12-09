"""Maker-checker for a cycle's school data, and Freeze (APU functional workflow, Part 2).

When a plan has "Changes need verification" on (switched on after the initial bulk upload):
  * Every add, change or delete of a course (TT Section), category, faculty member or meeting is applied at once
    and logged as a Pending TT Change, with the values before and after.
  * The other group of the same school verifies it: a PO's change needs a PC, a PC's change needs a PO.
    Programme-office users (Timetable Manager) count as PO. Nobody verifies their own change.
  * Verified keeps the change. Rejected puts the record back as it was before the change.
  * Further edits to a record that already has a pending change are folded into that one change, so the checker
    always compares against the last verified state.
  * A PO changing only Scheduling_Type / Scheduling_Count of a category needs no verification (workflow doc).
Freeze locks the cycle's data until it is unfrozen; pending changes must be settled first.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import now_datetime

from timetable_app.school_scope import SCHOOL_ROLES, UNSCOPED_ROLES, record_schools, role_schools

# TT Faculty is not tracked: faculty availability is edited without verification (APU workflow doc); who teaches a
# course is a TT Section change, which is.
TRACKED = ("TT Section", "TT Category", "TT Meeting")
NO_CHECK_FOR_PO = {"TT Category": {"choice_type", "choice_count"}}  # Scheduling_Type / Scheduling_Count
SKIP_FIELDS = {"plan", "section_key"}
TITLE = {
	"TT Section": lambda v: f"{v.get('course_code')} section {v.get('section_number') or 1}",
	"TT Category": lambda v: v.get("category_id"),
	"TT Faculty": lambda v: v.get("faculty_name") or v.get("faculty_id"),
	"TT Meeting": lambda v: f"{v.get('program_id')} meeting",
}


def _values(doc) -> dict:
	meta = frappe.get_meta(doc.doctype)
	out = {}
	for f in meta.fields:
		if (
			f.fieldtype in ("Section Break", "Column Break", "Tab Break", "Table")
			or f.fieldname in SKIP_FIELDS
		):
			continue
		v = doc.get(f.fieldname)
		out[f.fieldname] = str(v) if v is not None and not isinstance(v, int | float | str) else v
	return out


def _norm(v):
	return "" if v in (None, 0, 0.0, "0") else str(v).strip()


def _changed(before: dict | None, after: dict | None) -> list[str]:
	if before is None or after is None:
		return []
	return sorted(k for k in after if _norm(after.get(k)) != _norm(before.get(k)))


def _plan_flags(plan: str) -> dict:
	return frappe.db.get_value("TT Plan", plan, ["require_verification", "frozen"], as_dict=True) or {}


def maker_group(user: str, schools: set[str]) -> str:
	"""PO or PC for this user on these schools. Programme office (no school role needed) counts as PO."""
	roles = set(frappe.get_roles(user))
	if roles & UNSCOPED_ROLES or user == "Administrator":
		return "PO"
	# school RW roles tagged with the record's schools; a record with no school yet uses all of the person's RW roles
	groups = {
		SCHOOL_ROLES[r][0]
		for r, tagged in role_schools(user).items()
		if r.endswith("_RW") and (not schools or tagged & schools)
	}
	return "PO" if "PO" in groups else "PC" if "PC" in groups else "PO"


def can_check(change, user: str | None = None) -> bool:
	"""May this user verify or reject the change? The other group of the same school, never the maker."""
	user = user or frappe.session.user
	if change.status != "Pending" or change.maker == user:
		return False
	roles = set(frappe.get_roles(user))
	schools = {s for s in (change.schools or "").split(",") if s}
	other = "PC" if change.maker_group == "PO" else "PO"
	# workflow roles: the programme office is the PO side of every school
	if other == "PO" and (roles & UNSCOPED_ROLES or user == "Administrator"):
		return True
	mine = role_schools(user).get(f"{other}_RW", set())
	return bool(mine & schools) if schools else bool(mine)


# --------------------------------------------------------------------------- logging (doc_events)


def _skip(doc) -> bool:
	return (
		doc.doctype not in TRACKED
		or doc.flags.tt_restoring
		or doc.flags.tt_system
		or frappe.flags.in_install
		or frappe.flags.in_migrate
		or not doc.get("plan")
		or not (_plan_flags(doc.plan).get("require_verification") or _upload_row(doc))
	)


def _upload_row(doc) -> bool:
	"""A Course_Plan row written by an upload: verified by the other office of its school even before verification is
	switched on (APU workflow: rows of the initial bulk upload by the PO must be verified by the school's PC)."""
	return doc.doctype == "TT Section" and bool(getattr(frappe.local, "tt_upload_logging", False))


def on_update(doc, method=None):
	if _skip(doc):
		return
	before_doc = doc.get_doc_before_save()
	_log(doc, None if before_doc is None else _values(before_doc), _values(doc))


def on_trash(doc, method=None):
	if _skip(doc):
		return
	_log(doc, _values(doc), None)


def _log(doc, before: dict | None, after: dict | None):
	user = frappe.session.user
	pending = frappe.db.get_value(
		"TT Change", {"ref_doctype": doc.doctype, "ref_name": doc.name, "status": "Pending"}, "name"
	)
	change = frappe.get_doc("TT Change", pending) if pending else None
	if change:
		before = json.loads(change.before) if change.before else None  # compare with the last verified state
	if before is None and after is None:  # added and deleted again before anyone verified it
		change and change.delete(ignore_permissions=True)
		return
	fields = _changed(before, after)
	if before is not None and after is not None and not fields:  # edited back to the verified state
		change and change.delete(ignore_permissions=True)
		return
	values = after or before
	schools, _any = record_schools(doc.doctype, {**values, "plan": doc.plan})
	group = maker_group(user, schools)
	if group == "PO" and fields and set(fields) <= NO_CHECK_FOR_PO.get(doc.doctype, set()) and not change:
		return
	change = change or frappe.new_doc("TT Change")
	change.update({
		"plan": doc.plan, "ref_doctype": doc.doctype, "ref_name": doc.name, "title": TITLE[doc.doctype](values),
		"action": "Added" if before is None else "Deleted" if after is None else "Changed",
		"schools": ",".join(sorted(schools)), "status": "Pending", "maker": user, "maker_group": group,
		"changed_on": now_datetime(), "changed_fields": ", ".join(fields),
		"before": json.dumps(before, default=str) if before is not None else None,
		"after": json.dumps(after, default=str) if after is not None else None,
	})  # fmt: skip
	# system log written for whoever made the change; nobody writes TT Change directly
	change.save(ignore_permissions=True)


# --------------------------------------------------------------------------- freeze guard


def assert_not_frozen(plan: str):
	if frappe.db.get_value("TT Plan", plan, "frozen"):
		frappe.throw(_("This cycle is frozen. Unfreeze it before changing its data."), title=_("Frozen"))
