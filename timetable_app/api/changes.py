"""Changes to verify (maker-checker) and Freeze for a cycle. Rules: see timetable_app/maker_checker.py."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from timetable_app.api.common import check_plan, require_manager
from timetable_app.maker_checker import TRACKED, can_check

STATUSES = ("Pending", "Verified", "Rejected")


def _diff(c) -> list[dict]:
	before = json.loads(c.before) if c.before else {}
	after = json.loads(c.after) if c.after else {}
	meta = frappe.get_meta(c.ref_doctype)
	if c.action == "Changed":
		keys = [k.strip() for k in (c.changed_fields or "").split(",") if k.strip()]
	else:
		keys = [k for k, v in (after or before).items() if v not in (None, "", 0)]
	return [
		{"field": k, "label": _(meta.get_label(k)), "before": before.get(k), "after": after.get(k)}
		for k in keys
	]


@frappe.whitelist(methods=["GET"])
def get_changes(plan: str, status: str = "Pending", limit: int = 300) -> dict:
	check_plan(plan)
	if status not in STATUSES:
		frappe.throw(_("Unknown status {0}.").format(status))
	rows = frappe.get_list(
		"TT Change",
		filters={"plan": plan, "status": status},
		fields=["name", "ref_doctype", "ref_name", "title", "action", "schools", "status", "maker", "maker_group", "changed_on",
				"checker", "checked_on", "comment", "changed_fields", "before", "after"],
		order_by="changed_on desc",
		limit_page_length=min(cint(limit) or 300, 1000),
	)  # fmt: skip
	names = {r.maker for r in rows} | {r.checker for r in rows if r.checker}
	full = dict(
		frappe.get_all(
			"User", filters={"name": ("in", list(names) or [""])}, fields=["name", "full_name"], as_list=True
		)
	)
	out = []
	for r in rows:
		out.append({
			**{k: r[k] for k in ("name", "ref_doctype", "ref_name", "title", "action", "status", "maker_group", "changed_on", "checked_on", "comment")},
			"schools": [s for s in (r.schools or "").split(",") if s],
			"maker": r.maker, "maker_name": full.get(r.maker) or r.maker, "checker_name": full.get(r.checker) or r.checker,
			"can_check": can_check(r), "mine": r.maker == frappe.session.user, "diff": _diff(r),
		})  # fmt: skip
	p = frappe.db.get_value(
		"TT Plan", plan, ["require_verification", "frozen", "frozen_by", "frozen_on", "status"], as_dict=True
	)
	pending = frappe.get_list(
		"TT Change",
		filters={"plan": plan, "status": "Pending"},
		fields=["name", "maker", "maker_group", "schools", "status"],
		limit_page_length=0,
	)
	return {
		"changes": out,
		"pending": len(pending),
		"waiting_for_me": sum(1 for c in pending if can_check(c)),
		"plan": {**p, "frozen_by_name": frappe.utils.get_fullname(p.frozen_by) if p.frozen_by else None},
	}


@frappe.whitelist(methods=["GET"])
def get_pending_refs(plan: str, doctype: str) -> list[str]:
	"""Records of one type with a change waiting for verification (for the Pending tag on list pages)."""
	check_plan(plan)
	if doctype not in TRACKED:
		return []  # not verified (e.g. faculty availability): nothing is ever pending
	return frappe.get_list("TT Change", filters={"plan": plan, "ref_doctype": doctype, "status": "Pending"}, pluck="ref_name", limit_page_length=0)


def _load(change: str):
	c = frappe.get_doc("TT Change", change)
	check_plan(c.plan)
	if c.status != "Pending":
		frappe.throw(_("This change was already {0}.").format(_(c.status).lower()))
	if not can_check(c):
		frappe.throw(
			_(
				"Only the other group of the same school can verify this change ({0} made it), and not the person who made it."
			).format(c.maker_group),
			frappe.PermissionError,
		)
	return c


def _close(c, status: str, comment: str | None):
	c.update(
		{
			"status": status,
			"checker": frappe.session.user,
			"checked_on": now_datetime(),
			"comment": (comment or "").strip() or None,
		}
	)
	# maker-checker log: written only through these checked endpoints
	c.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def verify(changes: list[str] | str, comment: str | None = None) -> int:
	"""Verify one or more pending changes. All must be ones this user may verify."""
	if isinstance(changes, str):
		changes = frappe.parse_json(changes) if changes.startswith("[") else [changes]
	docs = [_load(name) for name in dict.fromkeys(changes or [])]
	for c in docs:
		_close(c, "Verified", comment)
	return len(docs)


@frappe.whitelist(methods=["POST"])
def reject(change: str, comment: str | None = None) -> None:
	"""Reject a pending change and put the record back as it was before it."""
	c = _load(change)
	if not (comment or "").strip():
		frappe.throw(_("Say why the change is rejected, so the person who made it knows what to fix."))
	_restore(c)
	_close(c, "Rejected", comment)


def _restore(c):
	before = json.loads(c.before) if c.before else None
	dt, name = c.ref_doctype, c.ref_name
	exists = frappe.db.exists(dt, name)
	# The checker is authorised by the maker-checker rule above, so the undo runs as a system action and is not
	# itself logged as a new change or held to the editor's school (it restores the last verified state).
	if before is None:
		if exists:
			doc = frappe.get_doc(dt, name)
			doc.flags.update(tt_restoring=True, tt_system=True)
			doc.delete(ignore_permissions=True)
		return
	if exists:
		doc = frappe.get_doc(dt, name)
		doc.update(before)
		doc.flags.update(tt_restoring=True, tt_system=True)
		doc.save(ignore_permissions=True)
		return
	doc = frappe.get_doc({"doctype": dt, "plan": c.plan, **before})
	doc.flags.update(tt_restoring=True, tt_system=True)
	doc.insert(ignore_permissions=True, set_name=name)


# --------------------------------------------------------------------------- plan switches (programme office)


@frappe.whitelist(methods=["POST"])
def set_verification(plan: str, enabled: int) -> None:
	check_plan(plan, "write")
	require_manager()
	if not cint(enabled) and frappe.db.exists("TT Change", {"plan": plan, "status": "Pending"}):
		frappe.throw(_("Verify or reject the pending changes before turning verification off."))
	frappe.db.set_value("TT Plan", plan, "require_verification", 1 if cint(enabled) else 0)


@frappe.whitelist(methods=["POST"])
def freeze(plan: str) -> None:
	check_plan(plan, "write")
	require_manager()
	n = frappe.db.count("TT Change", {"plan": plan, "status": "Pending"})
	if n:
		frappe.throw(
			_("{0} changes still wait for verification. Verify or reject them before freezing.").format(n)
		)
	if frappe.db.exists("TT Version", {"plan": plan, "run_status": ("in", ["Queued", "Running"])}):
		frappe.throw(_("A timetable is being generated. Wait for it to finish before freezing."))
	frappe.db.set_value(
		"TT Plan", plan, {"frozen": 1, "frozen_by": frappe.session.user, "frozen_on": now_datetime()}
	)


@frappe.whitelist(methods=["POST"])
def unfreeze(plan: str) -> None:
	check_plan(plan, "write")
	require_manager()
	frappe.db.set_value("TT Plan", plan, {"frozen": 0, "frozen_by": None, "frozen_on": None})
