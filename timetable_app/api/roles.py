"""Roles & Permissions for the Timetable app (Settings dialog).

Roles shown: the app's own roles, the four school roles (PO_RO / PO_RW / PC_RO / PC_RW), roles that already have
rights on a Timetable DocType, and roles created here. For each role it shows and edits the role's level-0 rights on
Timetable DocTypes through Frappe's permission manager, and who holds the role. Each holder can be tagged with
campuses (a User Permission, for all their roles) and, on a school role, with the schools they work on (TT Role
School). Everything here is a permission-management action, so only a System Manager may do it.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.core.page.permission_manager import permission_manager as pm
from frappe.permissions import setup_custom_perms

from timetable_app.school_scope import SCHOOL_ROLES

MODULE = "Timetable Generator"
VIEW_ROLE = "Timetable Viewer"
ADMIN_ROLE, SUPER_ADMIN_ROLE = "Timetable Admin", "Timetable Super Admin"
APP_ROLES = ["Timetable Super Admin", "Timetable Admin", "Timetable Manager", "Timetable Approver", "Timetable Viewer"]  # shipped with the app: cannot be removed here
NOT_LISTED = {"TT Role School"}  # who-works-on-which-school records: managed on the Users tab, not given to roles
HIDDEN_ROLES = {"System Manager", "Administrator", "Guest", "All", "Desk User"}  # never edited from this screen
PTYPES = ["read", "write", "create", "delete", "submit", "cancel", "amend"]
SUBMIT_ONLY = {"submit", "cancel", "amend"}
# turning a right on also turns on what it needs; turning one off turns off what needs it
NEEDS = {"write": ["read"], "create": ["read", "write"], "delete": ["read"], "submit": ["read", "write"],
		 "cancel": ["read", "write", "submit"], "amend": ["read", "write", "submit", "cancel"]}  # fmt: skip
# what the screens call these record types (APU wording: a plan is a "Term", its terms are "Sub-terms")
LABELS = {"TT Plan": "Semester plan", "TT Term": "Term"}
SCREENS = {
	"TT Plan": "Semester plans", "TT Section": "Course Plan", "TT Faculty": "Faculty availability", "TT Room": "Classrooms & labs",
	"TT Category": "Categories", "TT Meeting": "Meeting Slots", "TT Term": "Semester plan setup", "TT Programme": "Semester plan setup",
	"TT Version": "Versions & approval", "TT Entry": "Review & adjust", "TT Settings": "Settings", "TT Campus": "Master Data",
	"TT School": "Master Data", "TT Programme Master": "Master Data", "TT Cohort": "Master Data", "TT Room Master": "Master Data",
	"TT Faculty Master": "Master Data", "TT Time Slot": "Master Data",
}  # fmt: skip


def _require_admin():
	# Hardcoded on purpose: changing role rights and role holders is permission management,
	# which only a System Manager may do (the DocPerm table cannot guard itself).
	if "System Manager" not in frappe.get_roles():
		frappe.throw(_("Only a System Manager can manage roles and permissions."), frappe.PermissionError)


# Roles a Timetable Admin / Super Admin may give or take away (APU workflow: admins configure the school-level roles
# and assign people to them). App roles and role rights stay with the System Manager.
GRANTABLE_BY_ADMINS = {*SCHOOL_ROLES, VIEW_ROLE}


def _access_scope() -> set[str] | None:
	"""Who may manage people on Users & access, and where. None: every campus (System Manager, Super Admin); a set:
	an Admin's campuses. Hardcoded roles: the APU workflow defines these two admin roles by campus scope, which the
	permission table cannot express."""
	roles = set(frappe.get_roles())
	if "System Manager" in roles or SUPER_ADMIN_ROLE in roles:
		return None
	if ADMIN_ROLE in roles:
		from timetable_app.permissions import allowed_campuses

		campuses = set(allowed_campuses() or [])
		if not campuses:
			frappe.throw(_("A Timetable Admin needs a campus. Ask a System Manager to set yours."), frappe.PermissionError)
		return campuses
	frappe.throw(_("Only a System Manager or a Timetable Admin can manage users and access."), frappe.PermissionError)


def _is_system_manager() -> bool:
	return "System Manager" in frappe.get_roles()


# --------------------------------------------------------------------------- which roles


def _schools() -> list[dict]:
	return frappe.get_all(
		"TT School", filters={"disabled": 0}, fields=["name", "school_code", "school_name", "campus"], order_by="school_code asc, campus asc"
	)


def _app_doctypes() -> list[str]:
	return frappe.get_all("DocType", filters={"module": MODULE, "istable": 0, "name": ("not in", list(NOT_LISTED))}, pluck="name", order_by="name asc")


def _extra_roles() -> list[str]:
	return [r for r in (frappe.db.get_single_value("TT Settings", "extra_roles") or "").split("\n") if r.strip()]


def _set_extra_roles(roles: list[str]):
	frappe.db.set_single_value("TT Settings", "extra_roles", "\n".join(dict.fromkeys(roles)))


def _managed_roles() -> list[str]:
	doctypes = _app_doctypes()
	with_rights = set(frappe.get_all("DocPerm", filters={"parent": ("in", doctypes)}, pluck="role"))
	with_rights |= set(frappe.get_all("Custom DocPerm", filters={"parent": ("in", doctypes)}, pluck="role"))
	wanted = [*APP_ROLES, *SCHOOL_ROLES, *sorted(with_rights), *_extra_roles()]
	existing = set(frappe.get_all("Role", filters={"name": ("in", wanted)}, pluck="name"))
	return [r for r in dict.fromkeys(wanted) if r in existing and r not in HIDDEN_ROLES]


def _check_role(role: str):
	if role not in _managed_roles():
		frappe.throw(_("{0} cannot be managed here.").format(role))


# --------------------------------------------------------------------------- roles and users


def _role_description(role: str) -> str:
	"""Plain-language line for the access screens."""
	if role in SCHOOL_ROLES:
		_g, group, access = SCHOOL_ROLES[role]
		what = "can change records of their schools" if access == "Read-write" else "can view only"
		return f"{group} · {access}: {what}"
	from timetable_app.setup import ROLES

	return ROLES.get(role, "")


def _role_row(role: str, users: int) -> dict:
	school = role in SCHOOL_ROLES
	return {
		"role": role,
		"users": users,
		"locked": role in APP_ROLES or school,
		"kind": "app" if role in APP_ROLES else "school" if school else "other",
		"description": _role_description(role),
		"group": SCHOOL_ROLES[role][1] if school else None,
		"can_edit": role.endswith("_RW") if school else None,
	}


@frappe.whitelist(methods=["GET"])
def get_roles() -> dict:
	scope = _access_scope()
	roles = _managed_roles()
	counts: dict[str, int] = {}
	for r in frappe.get_all("Has Role", filters={"role": ("in", roles or [""]), "parenttype": "User"}, fields=["role", "parent"]):
		counts[r.role] = counts.get(r.role, 0) + 1
	return {
		"roles": [_role_row(r, counts.get(r, 0)) for r in roles],
		"campuses": [c for c in frappe.get_all("TT Campus", pluck="name", order_by="name asc") if scope is None or c in scope],
		"schools": [s for s in _schools() if scope is None or s.campus in scope],
		"view_role": VIEW_ROLE,  # school-role holders keep it so they can sign in
		# what this person may do here: give these roles; limit people to these campuses (None: any)
		"grantable": roles if _is_system_manager() else [r for r in roles if r in GRANTABLE_BY_ADMINS],
		"campus_scope": sorted(scope) if scope is not None else None,
		"can_manage_roles": _is_system_manager(),
	}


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
	if role in APP_ROLES or role in SCHOOL_ROLES:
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
	rows = frappe.get_all("User", filters={"name": ("in", users or [""])}, fields=["name", "email", "full_name", "enabled"], order_by="full_name asc")
	campuses = _campus_map([r.name for r in rows])
	schools = _school_map(role, [r.name for r in rows])
	for r in rows:
		r["campuses"] = campuses.get(r.name, [])
		r["schools"] = schools.get(r.name, [])
	return rows


def _school_map(role: str, users: list[str]) -> dict[str, list[str]]:
	"""{user: [TT School names]} tagged to this school role."""
	out: dict[str, list[str]] = {}
	if role not in SCHOOL_ROLES:
		return out
	for t in frappe.get_all("TT Role School", filters={"role": role, "user": ("in", users or [""])}, fields=["user", "school"]):
		out.setdefault(t.user, []).append(t.school)
	return out


def _set_schools(role: str, user: str, schools: list[str]) -> list[str]:
	if role not in SCHOOL_ROLES:
		frappe.throw(_("Schools can only be tagged to {0}.").format(", ".join(SCHOOL_ROLES)))
	wanted = sorted({(s or "").strip() for s in schools} - {""})
	campus_of = dict(frappe.get_all("TT School", filters={"name": ("in", wanted or [""])}, fields=["name", "campus"], as_list=True))
	limited = _campus_map([user]).get(user)
	for s in wanted:
		if s not in campus_of:
			frappe.throw(_("School {0} not found.").format(s))
		if limited and campus_of[s] not in limited:
			frappe.throw(
				_("{0} is on campus {1}, which this person cannot see. Add the campus first.").format(
					_school_code(s), campus_of[s]
				)
			)
	for t in frappe.get_all("TT Role School", filters={"user": user, "role": role}, fields=["name", "school"]):
		if t.school not in wanted:
			# system write: the calling endpoint has checked who may change this person's access
			frappe.delete_doc("TT Role School", t.name, ignore_permissions=True)
	have = set(frappe.get_all("TT Role School", filters={"user": user, "role": role}, pluck="school"))
	for s in wanted:
		if s not in have:
			frappe.get_doc({"doctype": "TT Role School", "user": user, "role": role, "school": s}).insert(ignore_permissions=True)
	return wanted


@frappe.whitelist(methods=["POST"])
def set_user_schools(role: str, user: str, schools: list[str] | None = None) -> list[str]:
	"""The schools a school-role holder works on with this role. No school: they can view but not change."""
	_require_admin()
	_check_role(role)
	user = _user(user).name
	if role not in frappe.get_roles(user):
		frappe.throw(_("{0} does not have {1}.").format(user, role))
	if isinstance(schools, str):
		schools = frappe.parse_json(schools)
	return _set_schools(role, user, list(schools or []))


def _campus_map(users: list[str]) -> dict[str, list[str]]:
	out: dict[str, list[str]] = {}
	for p in frappe.get_all(
		"User Permission", filters={"user": ("in", users or [""]), "allow": "TT Campus"}, fields=["user", "for_value"], order_by="for_value asc"
	):
		out.setdefault(p.user, []).append(p.for_value)
	return out


def _school_code(name: str) -> str:
	return frappe.db.get_value("TT School", name, "school_code") or name


def _set_campuses(user: str, campuses: list[str]) -> list[str]:
	"""Set the person's campuses; school tags on other campuses are removed. Returns the removed school codes."""
	wanted = sorted({(c or "").strip() for c in campuses} - {""})
	for c in wanted:
		if not frappe.db.exists("TT Campus", c):
			frappe.throw(_("Campus {0} not found.").format(c))
	for p in frappe.get_all("User Permission", filters={"user": user, "allow": "TT Campus"}, fields=["name", "for_value"]):
		if p.for_value not in wanted:
			# system write: the calling endpoint has checked who may change this person's access
			frappe.delete_doc("User Permission", p.name, ignore_permissions=True)
	have = set(frappe.get_all("User Permission", filters={"user": user, "allow": "TT Campus"}, pluck="for_value"))
	for c in wanted:
		if c not in have:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "TT Campus", "for_value": c, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
	removed = []
	if wanted:
		tags = frappe.get_all("TT Role School", filters={"user": user}, fields=["name", "school"])
		campus_of = dict(frappe.get_all("TT School", filters={"name": ("in", [t.school for t in tags] or [""])}, fields=["name", "campus"], as_list=True))
		for t in tags:
			if campus_of.get(t.school) not in wanted:
				removed.append(_school_code(t.school))
				frappe.delete_doc("TT Role School", t.name, ignore_permissions=True)
	return sorted(set(removed))


@frappe.whitelist(methods=["POST"])
def set_user_campuses(user: str, campuses: list[str] | None = None) -> dict:
	"""Limit a person to these campuses' plans and master data. An empty list removes the limit (all campuses).
	School tags on campuses they no longer see are removed; returns {"campuses": [...], "removed_schools": [codes]}."""
	_require_admin()
	user = _user(user).name
	if isinstance(campuses, str):
		campuses = frappe.parse_json(campuses)
	removed = _set_campuses(user, list(campuses or []))
	return {"campuses": _campus_map([user]).get(user, []), "removed_schools": removed}


@frappe.whitelist(methods=["GET"])
def get_people() -> list[dict]:
	"""Everyone holding a role managed here, with their campuses and, per role, their schools. An Admin sees the people
	on their campuses and can change those limited to them ("editable")."""
	scope = _access_scope()
	roles = _managed_roles()
	held = frappe.get_all(
		"Has Role", filters={"role": ("in", roles or [""]), "parenttype": "User", "parent": ("not in", ["Administrator", "Guest"])},
		fields=["parent", "role"],
	)
	names = sorted({h.parent for h in held})
	users = frappe.get_all("User", filters={"name": ("in", names or [""])}, fields=["name", "email", "full_name", "enabled", "user_image"], order_by="full_name asc")
	campuses = _campus_map(names)
	tags: dict[tuple[str, str], list[str]] = {}
	for t in frappe.get_all("TT Role School", filters={"user": ("in", names or [""])}, fields=["user", "role", "school"]):
		tags.setdefault((t.user, t.role), []).append(t.school)
	order = {r: i for i, r in enumerate(roles)}
	by_user: dict[str, list[str]] = {}
	for h in held:
		by_user.setdefault(h.parent, []).append(h.role)
	def editable(user_campuses: list[str]) -> bool:
		return scope is None or (bool(user_campuses) and set(user_campuses) <= scope)

	return [
		{
			"editable": editable(campuses.get(u.name, [])),
			"name": u.name, "email": u.email, "full_name": u.full_name, "enabled": u.enabled, "user_image": u.user_image,
			"campuses": campuses.get(u.name, []),
			"roles": [
				{"role": r, "school_role": r in SCHOOL_ROLES, "schools": sorted(tags.get((u.name, r), []))}
				for r in sorted(set(by_user.get(u.name, [])), key=order.get)
			],
		}
		for u in users
		if scope is None or set(campuses.get(u.name, [])) & scope
	]


@frappe.whitelist(methods=["POST"])
def add_access(user: str, role: str, campuses: list[str] | None = None, schools: list[str] | None = None) -> None:
	"""Give a person a role and, in the same step, their campuses (for all roles) and schools (for this role).
	campuses None leaves their campuses as they are."""
	_require_admin()
	_check_role(role)
	doc = _user(user)
	user = doc.name
	if not doc.enabled:
		frappe.throw(_("User {0} is disabled.").format(user))
	schools = frappe.parse_json(schools) if isinstance(schools, str) else list(schools or [])
	if schools and role not in SCHOOL_ROLES:
		frappe.throw(_("Schools can only be tagged to {0}.").format(", ".join(SCHOOL_ROLES)))
	if campuses is not None:
		_set_campuses(user, frappe.parse_json(campuses) if isinstance(campuses, str) else list(campuses))
	_give(doc, role)
	if role in SCHOOL_ROLES:
		_set_schools(role, user, schools)


@frappe.whitelist(methods=["POST"])
def save_person_access(user: str, roles: list[dict] | None = None, campuses: list[str] | None = None) -> dict:
	"""Set everything about one person's Timetable access in one step.

	roles: [{"role": ..., "schools": [TT School names]}] for every role managed here that they should hold;
	managed roles not listed are taken away. campuses: their campus limit (empty: every campus).
	School-role holders keep Timetable Viewer so they can sign in. Returns their row as get_people shows it."""
	scope = _access_scope()
	doc = _user(user)
	user = doc.name
	roles = frappe.parse_json(roles) if isinstance(roles, str) else list(roles or [])
	campuses = frappe.parse_json(campuses) if isinstance(campuses, str) else list(campuses or [])
	managed = set(_managed_roles())
	wanted: dict[str, list[str]] = {}
	for r in roles:
		role = (r or {}).get("role") if isinstance(r, dict) else None
		if not role or role not in managed:
			frappe.throw(_("{0} cannot be managed here.").format(role))
		schools = list(r.get("schools") or [])
		if schools and role not in SCHOOL_ROLES:
			frappe.throw(_("Schools can only be tagged to {0}.").format(", ".join(SCHOOL_ROLES)))
		wanted[role] = schools
	# one school role per school: PO and PC check each other's changes (maker-checker), so one person can't be both
	seen: dict[str, str] = {}
	for role, schools in wanted.items():
		for school in schools:
			if school in seen:
				frappe.throw(
					_("{0} is set for both {1} and {2}. Choose one access level per school.").format(
						_school_code(school), seen[school], role
					)
				)
			seen[school] = role
	if set(wanted) & {*SCHOOL_ROLES, ADMIN_ROLE, SUPER_ADMIN_ROLE}:
		wanted.setdefault(VIEW_ROLE, [])  # needed to sign in and see the semester plans
	held = set(frappe.get_roles(user)) & managed
	if not _is_system_manager():
		_check_admin_change(scope, user, held, set(wanted), campuses)
	if (set(wanted) - held) and not doc.enabled:
		frappe.throw(_("User {0} is disabled.").format(user))

	_set_campuses(user, campuses)  # first, so school tags are checked against the new campuses
	doc.flags.ignore_permissions = True  # system write: the calling endpoint has checked who may change this person's access
	if add := [r for r in wanted if r not in held]:
		doc.add_roles(*add)
	if drop := [r for r in held if r not in wanted]:
		doc.remove_roles(*drop)
		for name in frappe.get_all("TT Role School", filters={"user": user, "role": ("in", drop)}, pluck="name"):
			frappe.delete_doc("TT Role School", name, ignore_permissions=True)
	for role, schools in wanted.items():
		if role in SCHOOL_ROLES:
			_set_schools(role, user, schools)
	return next((p for p in get_people() if p["name"] == user), {"name": user, "roles": [], "campuses": campuses})


def _check_admin_change(scope: set[str] | None, user: str, held: set[str], wanted: set[str], campuses: list[str]):
	"""What a Timetable Admin / Super Admin may change for one person."""
	changed = held ^ wanted
	if not_theirs := sorted(changed - GRANTABLE_BY_ADMINS):
		frappe.throw(_("Only a System Manager can give or remove {0}.").format(", ".join(not_theirs)), frappe.PermissionError)
	if scope is None:
		return
	current = set(_campus_map([user]).get(user, []))
	if (held or current) and not (current and current <= scope):
		frappe.throw(_("This person works on other campuses too; ask a System Manager or Super Admin."), frappe.PermissionError)
	if not campuses or not set(campuses) <= scope:
		frappe.throw(_("Choose the person's campuses from yours: {0}.").format(", ".join(sorted(scope))), frappe.PermissionError)


def _user(user: str):
	"""The User for an ID or an email address. Newer Frappe gives new users random IDs, so callers may pass either."""
	if user and not frappe.db.exists("User", user):
		user = frappe.db.get_value("User", {"email": user}) or user
	if not user or not frappe.db.exists("User", user):
		frappe.throw(_("User {0} not found.").format(user))
	if user in ("Administrator", "Guest"):
		frappe.throw(_("Choose a person's account, not {0}.").format(user))
	return frappe.get_doc("User", user)


def _give(doc, role: str):
	doc.flags.ignore_permissions = True  # system write: callers checked who may give this role
	# school-role holders also get Viewer so they can sign in and view until school-level editing is on
	doc.add_roles(*([role, VIEW_ROLE] if role in SCHOOL_ROLES else [role]))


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
	doc = _user(user)
	user = doc.name
	doc.remove_roles(role)
	for name in frappe.get_all("TT Role School", filters={"user": user, "role": role}, pluck="name"):
		frappe.delete_doc("TT Role School", name)  # their schools went with the role


@frappe.whitelist(methods=["POST"])
def create_staff_user(
	email: str, first_name: str, role: str | None = None, last_name: str | None = None, send_welcome_email: int = 1, campuses: list[str] | None = None,
	schools: list[str] | None = None,
) -> str:
	scope = _access_scope()
	email = (email or "").strip().lower()
	if not frappe.utils.validate_email_address(email):
		frappe.throw(_("Enter a valid email address."))
	if frappe.db.exists("User", email) or frappe.db.exists("User", {"email": email}):
		frappe.throw(_("A user with {0} already exists. Add them from the Users tab instead.").format(email))
	if role:
		_check_role(role)
	schools = frappe.parse_json(schools) if isinstance(schools, str) else list(schools or [])
	campuses = frappe.parse_json(campuses) if isinstance(campuses, str) else list(campuses or [])
	if not _is_system_manager():
		if role and role not in GRANTABLE_BY_ADMINS:
			frappe.throw(_("Only a System Manager can give {0}.").format(role), frappe.PermissionError)
		if scope is not None and (not campuses or not set(campuses) <= scope):
			frappe.throw(_("Choose the person's campuses from yours: {0}.").format(", ".join(sorted(scope))), frappe.PermissionError)
	if schools and role not in SCHOOL_ROLES:
		frappe.throw(_("Schools can only be tagged to {0}.").format(", ".join(SCHOOL_ROLES)))
	doc = frappe.get_doc({
		"doctype": "User", "email": email, "first_name": (first_name or "").strip() or email, "last_name": (last_name or "").strip(),
		"user_type": "System User", "send_welcome_email": 1 if frappe.utils.cint(send_welcome_email) else 0,
	}).insert(ignore_permissions=True)  # fmt: skip  -- checked above: System Manager, or an admin within their campuses
	if role:
		_give(doc, role)
	if campuses:
		_set_campuses(doc.name, frappe.parse_json(campuses) if isinstance(campuses, str) else list(campuses))
	if schools:
		_set_schools(role, doc.name, schools)
	return doc.name


@frappe.whitelist(methods=["GET"])
def search_users(query: str = "") -> list[dict]:
	_access_scope()
	query = (query or "").strip()
	like = ["like", f"%{query}%"]
	or_filters = {"name": like, "email": like, "full_name": like} if query else None
	return frappe.get_list(
		"User",
		filters={"enabled": 1, "user_type": "System User", "name": ("not in", ["Administrator", "Guest"])},
		or_filters=or_filters,
		fields=["name", "email", "full_name"],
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
