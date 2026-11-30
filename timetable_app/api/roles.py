"""Roles & Permissions for the Timetable app (Settings dialog).

Roles shown: the app's own roles, the school roles (<SCHOOL>_PO_RO / _PO_RW / _PC_RO / _PC_RW for each Master
Data school), roles that already have rights on a Timetable DocType, and roles created here. For each role it
shows and edits the role's level-0 rights on Timetable DocTypes through Frappe's permission manager, and who
holds the role. Everything here is a permission-management action, so only a System Manager may do it.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.core.page.permission_manager import permission_manager as pm
from frappe.permissions import setup_custom_perms

MODULE = "Timetable Generator"
GROUPS = [("PO", "Programme Office"), ("PC", "Programme Coordinator")]
ACCESS = [("RO", "Read-only"), ("RW", "Read-write")]
VIEW_ROLE = "Timetable Viewer"
APP_ROLES = ["Timetable Manager", "Timetable Approver", "Timetable Viewer"]  # shipped with the app: cannot be removed here
HIDDEN_ROLES = {"System Manager", "Administrator", "Guest", "All", "Desk User"}  # never edited from this screen
PTYPES = ["read", "write", "create", "delete", "submit", "cancel", "amend"]
SUBMIT_ONLY = {"submit", "cancel", "amend"}
# turning a right on also turns on what it needs; turning one off turns off what needs it
NEEDS = {"write": ["read"], "create": ["read", "write"], "delete": ["read"], "submit": ["read", "write"],
		 "cancel": ["read", "write", "submit"], "amend": ["read", "write", "submit", "cancel"]}  # fmt: skip
# what the screens call these record types (APU wording: a plan is a "Term", its terms are "Sub-terms")
LABELS = {"TT Plan": "Term", "TT Term": "Sub-term"}
SCREENS = {
	"TT Plan": "Terms", "TT Section": "Course list", "TT Faculty": "Faculty availability", "TT Room": "Classrooms & labs",
	"TT Category": "Course categories", "TT Meeting": "Meetings", "TT Term": "Term setup", "TT Programme": "Term setup",
	"TT Version": "Versions & approval", "TT Entry": "Review & adjust", "TT Settings": "Settings", "TT Campus": "Master Data",
	"TT School": "Master Data", "TT Programme Master": "Master Data", "TT Cohort": "Master Data", "TT Room Master": "Master Data",
	"TT Faculty Master": "Master Data", "TT Time Slot": "Master Data",
}  # fmt: skip


def _require_admin():
	# Hardcoded on purpose: changing role rights and role holders is permission management,
	# which only a System Manager may do (the DocPerm table cannot guard itself).
	if "System Manager" not in frappe.get_roles():
		frappe.throw(_("Only a System Manager can manage roles and permissions."), frappe.PermissionError)


# --------------------------------------------------------------------------- which roles


def _schools() -> dict[str, str]:
	out = {}
	for s in frappe.get_all("TT School", filters={"disabled": 0}, fields=["school_code", "school_name"], order_by="school_code asc"):
		out.setdefault(s.school_code, s.school_name or s.school_code)
	return out


def _school_roles() -> dict[str, tuple[str, str, str]]:
	"""{role: (school_code, group label, access label)} for every Master Data school."""
	g, a = dict(GROUPS), dict(ACCESS)
	return {f"{code}_{gk}_{ak}": (code, g[gk], a[ak]) for code in _schools() for gk in g for ak in a}


def _app_doctypes() -> list[str]:
	return frappe.get_all("DocType", filters={"module": MODULE, "istable": 0}, pluck="name", order_by="name asc")


def _extra_roles() -> list[str]:
	return [r for r in (frappe.db.get_single_value("TT Settings", "extra_roles") or "").split("\n") if r.strip()]


def _set_extra_roles(roles: list[str]):
	frappe.db.set_single_value("TT Settings", "extra_roles", "\n".join(dict.fromkeys(roles)))


def _managed_roles() -> list[str]:
	doctypes = _app_doctypes()
	with_rights = set(frappe.get_all("DocPerm", filters={"parent": ("in", doctypes)}, pluck="role"))
	with_rights |= set(frappe.get_all("Custom DocPerm", filters={"parent": ("in", doctypes)}, pluck="role"))
	wanted = [*APP_ROLES, *sorted(with_rights), *_school_roles(), *_extra_roles()]
	existing = set(frappe.get_all("Role", filters={"name": ("in", wanted)}, pluck="name"))
	return [r for r in dict.fromkeys(wanted) if r in existing and r not in HIDDEN_ROLES]


def _check_role(role: str):
	if role not in _managed_roles():
		frappe.throw(_("{0} cannot be managed here.").format(role))


# --------------------------------------------------------------------------- roles and users


@frappe.whitelist(methods=["GET"])
def get_roles() -> dict:
	_require_admin()
	roles = _managed_roles()
	counts: dict[str, int] = {}
	for r in frappe.get_all("Has Role", filters={"role": ("in", roles or [""]), "parenttype": "User"}, fields=["role", "parent"]):
		counts[r.role] = counts.get(r.role, 0) + 1
	school = _school_roles()
	return {
		"roles": [
			{"role": r, "users": counts.get(r, 0), "locked": r in APP_ROLES,
			 "kind": "app" if r in APP_ROLES else "school" if r in school else "other",
			 "school": school[r][0] if r in school else None,
			 "description": f"{school[r][1]} · {school[r][2]}" if r in school else ""}
			for r in roles
		],  # fmt: skip
		"missing_school_roles": sorted(r for r in school if not frappe.db.exists("Role", r)),
		"campuses": frappe.get_all("TT Campus", pluck="name", order_by="name asc"),
	}


@frappe.whitelist(methods=["POST"])
def create_school_roles() -> int:
	"""Create the four roles of every Master Data school that does not have them yet. Safe to run again."""
	_require_admin()
	created = 0
	for role in _school_roles():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert()
			created += 1
	return created


@frappe.whitelist(methods=["POST"])
def create_role(role_name: str) -> str:
	_require_admin()
	role_name = (role_name or "").strip()
	if not role_name or len(role_name) > 100:
		frappe.throw(_("Give the role a name."))
	if role_name in HIDDEN_ROLES or frappe.db.exists("Role", role_name):
		frappe.throw(_("A role called {0} already exists.").format(role_name))
	frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1}).insert()
	_set_extra_roles([*_extra_roles(), role_name])
	return role_name


@frappe.whitelist(methods=["POST"])
def delete_role(role: str) -> None:
	"""Remove a role nobody holds: its Timetable rights and the role itself."""
	_require_admin()
	_check_role(role)
	if role in APP_ROLES:
		frappe.throw(_("{0} comes with the app and cannot be removed.").format(role))
	if frappe.db.exists("Has Role", {"role": role, "parenttype": "User"}):
		frappe.throw(_("Remove everyone from {0} first.").format(role))
	for name, parent in frappe.get_all("Custom DocPerm", filters={"role": role}, fields=["name", "parent"], as_list=True):
		frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)
		frappe.clear_cache(doctype=parent)
	frappe.delete_doc("Role", role)
	_set_extra_roles([r for r in _extra_roles() if r != role])


@frappe.whitelist(methods=["GET"])
def get_role_users(role: str) -> list[dict]:
	_require_admin()
	_check_role(role)
	users = frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent")
	rows = frappe.get_all("User", filters={"name": ("in", users or [""])}, fields=["name", "full_name", "enabled"], order_by="full_name asc")
	campuses = _campus_map([r.name for r in rows])
	for r in rows:
		r["campuses"] = campuses.get(r.name, [])
	return rows


def _campus_map(users: list[str]) -> dict[str, list[str]]:
	out: dict[str, list[str]] = {}
	for p in frappe.get_all(
		"User Permission", filters={"user": ("in", users or [""]), "allow": "TT Campus"}, fields=["user", "for_value"], order_by="for_value asc"
	):
		out.setdefault(p.user, []).append(p.for_value)
	return out


def _set_campuses(user: str, campuses: list[str]) -> list[str]:
	wanted = sorted({(c or "").strip() for c in campuses} - {""})
	for c in wanted:
		if not frappe.db.exists("TT Campus", c):
			frappe.throw(_("Campus {0} not found.").format(c))
	for p in frappe.get_all("User Permission", filters={"user": user, "allow": "TT Campus"}, fields=["name", "for_value"]):
		if p.for_value not in wanted:
			frappe.delete_doc("User Permission", p.name)
	have = set(frappe.get_all("User Permission", filters={"user": user, "allow": "TT Campus"}, pluck="for_value"))
	for c in wanted:
		if c not in have:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "TT Campus", "for_value": c, "apply_to_all_doctypes": 1}).insert()
	return wanted


@frappe.whitelist(methods=["POST"])
def set_user_campuses(user: str, campuses: list[str] | None = None) -> list[str]:
	"""Limit a person to these campuses' plans and master data. An empty list removes the limit (all campuses)."""
	_require_admin()
	_user(user)
	if isinstance(campuses, str):
		campuses = frappe.parse_json(campuses)
	return _set_campuses(user, list(campuses or []))


def _user(user: str):
	if not user or not frappe.db.exists("User", user):
		frappe.throw(_("User {0} not found.").format(user))
	if user in ("Administrator", "Guest"):
		frappe.throw(_("Choose a person's account, not {0}.").format(user))
	return frappe.get_doc("User", user)


def _give(doc, role: str):
	# school-role holders also get Viewer so they can sign in and view until school-level editing is on
	doc.add_roles(*([role, VIEW_ROLE] if role in _school_roles() else [role]))


@frappe.whitelist(methods=["POST"])
def add_member(role: str, user: str) -> None:
	_require_admin()
	_check_role(role)
	doc = _user(user)
	if not doc.enabled:
		frappe.throw(_("User {0} is disabled.").format(user))
	_give(doc, role)


@frappe.whitelist(methods=["POST"])
def remove_member(role: str, user: str) -> None:
	_require_admin()
	_check_role(role)
	_user(user).remove_roles(role)


@frappe.whitelist(methods=["POST"])
def create_staff_user(
	email: str, first_name: str, role: str | None = None, last_name: str | None = None, send_welcome_email: int = 1, campuses: list[str] | None = None
) -> str:
	_require_admin()
	email = (email or "").strip().lower()
	if not frappe.utils.validate_email_address(email):
		frappe.throw(_("Enter a valid email address."))
	if frappe.db.exists("User", email):
		frappe.throw(_("A user with {0} already exists. Add them from the Users tab instead.").format(email))
	if role:
		_check_role(role)
	doc = frappe.get_doc({
		"doctype": "User", "email": email, "first_name": (first_name or "").strip() or email, "last_name": (last_name or "").strip(),
		"user_type": "System User", "send_welcome_email": 1 if frappe.utils.cint(send_welcome_email) else 0,
	}).insert()  # fmt: skip
	if role:
		_give(doc, role)
	if campuses:
		_set_campuses(doc.name, frappe.parse_json(campuses) if isinstance(campuses, str) else list(campuses))
	return doc.name


@frappe.whitelist(methods=["GET"])
def search_users(query: str = "") -> list[dict]:
	_require_admin()
	query = (query or "").strip()
	or_filters = {"name": ["like", f"%{query}%"], "full_name": ["like", f"%{query}%"]} if query else None
	return frappe.get_list(
		"User",
		filters={"enabled": 1, "user_type": "System User", "name": ("not in", ["Administrator", "Guest"])},
		or_filters=or_filters,
		fields=["name", "full_name"],
		order_by="full_name asc",
		limit_page_length=20,
	)


# --------------------------------------------------------------------------- permissions


def _rights(doctype: str, role: str) -> dict:
	"""The role's level-0 rights on a DocType (custom rules if the DocType has any, else the standard ones)."""
	table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": doctype}) else "DocPerm"
	row = frappe.db.get_value(table, {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0}, PTYPES, as_dict=True) or {}
	return {p: int(row.get(p) or 0) for p in PTYPES}


@frappe.whitelist(methods=["GET"])
def get_role_permissions(role: str) -> list[dict]:
	_require_admin()
	_check_role(role)
	customised = set(frappe.get_all("Custom DocPerm", filters={"parent": ("in", _app_doctypes())}, pluck="parent"))
	out = []
	for dt in _app_doctypes():
		meta = frappe.get_meta(dt)
		out.append({
			"doctype": dt, "label": LABELS.get(dt, dt.removeprefix("TT ")), "screen": SCREENS.get(dt, ""), "submittable": bool(meta.is_submittable),
			"single": bool(meta.issingle), "customised": dt in customised, "rights": _rights(dt, role),
		})  # fmt: skip
	return out


@frappe.whitelist(methods=["POST"])
def set_permission(role: str, doctype: str, ptype: str, value: int) -> dict:
	"""Turn one right on or off, with the rights it needs / that need it. Returns the new rights."""
	_require_admin()
	_check_role(role)
	if doctype not in _app_doctypes():
		frappe.throw(_("{0} is not a Timetable document type.").format(doctype))
	if ptype not in PTYPES:
		frappe.throw(_("Unknown permission {0}.").format(ptype))
	submittable = frappe.get_meta(doctype).is_submittable
	if ptype in SUBMIT_ONLY and not submittable:
		frappe.throw(_("{0} cannot be submitted.").format(doctype))
	value = 1 if frappe.utils.cint(value) else 0
	if value:
		changes = {ptype: 1, **{p: 1 for p in NEEDS.get(ptype, [])}}
	else:
		changes = {ptype: 0, **{p: 0 for p, needs in NEEDS.items() if ptype in needs}}
	changes = {p: v for p, v in changes.items() if submittable or p not in SUBMIT_ONLY}

	setup_custom_perms(doctype)  # first change on this DocType: copy its standard rules so they can be edited
	if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0}):
		if not value:
			return _rights(doctype, role)  # the role has no rule here, so nothing to turn off
		pm.add(doctype, role, 0)
	for p, v in changes.items():
		pm.update(doctype, role, 0, p, v)
	return _rights(doctype, role)


@frappe.whitelist(methods=["POST"])
def reset_doctype(doctype: str) -> None:
	"""Back to the rights the app ships with, for every role on this DocType."""
	_require_admin()
	if doctype not in _app_doctypes():
		frappe.throw(_("{0} is not a Timetable document type.").format(doctype))
	pm.reset(doctype)
