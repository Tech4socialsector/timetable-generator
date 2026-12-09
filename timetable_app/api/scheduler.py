"""Readiness checks and timetable generation (background job)."""

from __future__ import annotations

import json
import time
import traceback

import frappe
from frappe import _
from frappe.utils import cint, now_datetime
from frappe.utils.background_jobs import create_job_id

from timetable_app.api.common import (
	build_context,
	check_plan,
	check_version,
	entry_dicts,
	is_manager,
	loads,
	lunch_slots,
	plan_rows,
	require_manager,
)
from timetable_app.api.master_checks import generation_checks, validate_rows
from timetable_app.engine import runner
from timetable_app.engine.checks import check_entries
from timetable_app.engine.preflight import run_preflight
from timetable_app.engine.scenario_builder import ScenarioBuilder, section_key, split_list
from timetable_app.timetable_generator.utils import plan_week

PROGRESS_EVENT = "tt_progress"
WEIGHT_MAP = {
	"meeting": "w_meeting",
	"faculty_rest": "w_faculty_rest",
	"faculty_free_day": "w_faculty_free_day",
	"session_gap": "w_session_gap",
	"balance": "w_balance",
	"building": "w_building",
	"layout": "w_layout",
}


def _version_weights(cfg: dict) -> dict:
	"""A version's recorded weights on the current scale; versions from before the 1,00,000 scale recorded them out of
	100 (and have no "weight_scale")."""
	if cfg.get("weight_scale") == runner.WEIGHT_SCALE:
		return {k: cfg.get(k, runner.WEIGHT_SCALE) for k in WEIGHT_MAP}
	factor = runner.WEIGHT_SCALE // runner.OLD_WEIGHT_SCALE
	return {k: cfg.get(k, runner.OLD_WEIGHT_SCALE) * factor for k in WEIGHT_MAP}


def overlapping_plans(plan: str) -> list[dict]:
	"""Other semester plans on the same campus whose dates overlap this one (they share the campus's rooms)."""
	p = frappe.db.get_value("TT Plan", plan, ["campus", "start_date", "end_date"], as_dict=True)
	if not (p and p.campus and p.start_date and p.end_date):
		return []
	return frappe.get_all(
		"TT Plan",
		filters={"campus": p.campus, "name": ("!=", plan), "start_date": ("<=", p.end_date), "end_date": (">=", p.start_date)},
		fields=["name", "plan_name", "start_date", "end_date"],
		order_by="start_date asc",
	)


@frappe.whitelist(methods=["GET"])
def get_overlapping_plans(plan: str) -> list[dict]:
	check_plan(plan)
	return [{**o, "start_date": str(o.start_date), "end_date": str(o.end_date)} for o in overlapping_plans(plan)]


def can_edit_preferences(user: str | None = None) -> bool:
	"""The programme office, or a Programme Office person with edit access to a school (APU workflow: the PO adjusts
	penalties between generation runs). Hardcoded: PO_RW is a workflow role the permission table cannot express."""
	from timetable_app.school_scope import role_schools

	return is_manager() or bool(role_schools(user).get("PO_RW"))


@frappe.whitelist(methods=["POST"])
def save_preferences(plan: str, values: dict | str) -> None:
	"""Save Rules & preferences. The programme office can change everything on the page; a school PO only the
	preference weights and which preferences are switched off."""
	check_plan(plan)
	values = frappe.parse_json(values) if isinstance(values, str) else dict(values or {})
	manager = is_manager()
	if not manager and not can_edit_preferences():
		frappe.throw(_("Only the programme office or a Programme Office (PO) editor can change preferences."), frappe.PermissionError)
	allowed = {*WEIGHT_MAP.values(), "preferences_off"}
	if manager:
		allowed |= {"cross_term_overlap", "time_limit", "num_workers"}
	refused = sorted(set(values) - allowed)
	if refused:
		frappe.throw(_("You cannot change {0} here.").format(", ".join(refused)), frappe.PermissionError)
	doc = frappe.get_doc("TT Plan", plan)
	if doc.status == "Finalised" or doc.frozen:
		frappe.throw(_("This semester plan is finalised or frozen; reopen it to change preferences."))
	for k, v in values.items():
		doc.set(k, cint(v) if k in WEIGHT_MAP.values() or k in ("cross_term_overlap", "time_limit", "num_workers") else (v or ""))
	# a school PO may lack write on the whole plan: this endpoint checked who may change which fields above
	doc.save(ignore_permissions=not manager)


def _data_rules(plan: str) -> list[dict]:
	"""Upload validations (Master Data, categories) plus what generation requires, on the plan's current data."""
	rows = plan_rows(plan)
	return validate_rows(rows, frappe.db.get_value("TT Plan", plan, "campus")) + generation_checks(rows)


@frappe.whitelist(methods=["GET"])
def get_penalty_info() -> dict:
	"""The original solver's penalty for each preference miss, which the weights scale (Rules & preferences)."""
	return {k: [{"base": runner._BASE[b], "what": what} for b, what in parts] for k, parts in runner.PENALTY_PARTS.items()}


def _cancel_key(version: str) -> str:
	return f"tt_cancel::{version}"


# --------------------------------------------------------------------------- readiness


def _build(plan: str, programme: str | None = None):
	"""Build the scenario; with `programme`, only the sections that programme takes part in."""
	rows = plan_rows(plan)
	if programme:
		rows["Sections"] = [r for r in rows["Sections"] if _in_programme(r, programme)]
	return ScenarioBuilder(rows, lunch_slots=lunch_slots(plan), week=plan_week(plan)).build()


def _in_programme(row: dict, programme: str) -> bool:
	return programme.upper() in split_list(row.get("program_ids") or "", upper=True)


def _programme_section_keys(plan: str, programme: str) -> set[str]:
	keys = set()
	for r in plan_rows(plan)["Sections"]:
		if r.get("course_code") and _in_programme(r, programme):
			try:
				keys.add(section_key(r["course_code"], r.get("section_number") or "1"))
			except ValueError:
				continue
	return keys


def _check_programme(plan: str, programme: str | None, keep_from: str | None) -> str | None:
	"""Validate the optional programme scope of a run; returns the programme id in upper case."""
	programme = (programme or "").strip().upper() or None
	if keep_from and not programme:
		frappe.throw(_("Choose a programme to keep the other programmes from a version."))
	if not programme:
		return None
	if not frappe.db.exists("TT Programme", {"plan": plan, "program_id": programme}):
		frappe.throw(_("Programme {0} is not part of this semester plan.").format(programme))
	if not _programme_section_keys(plan, programme):
		frappe.throw(_("Programme {0} has no courses in this semester plan.").format(programme))
	if keep_from:
		kv = check_version(keep_from)
		if kv.plan != plan:
			frappe.throw(_("The version to keep other programmes from belongs to another semester plan."))
		if kv.run_status != "Completed":
			frappe.throw(_("Keep other programmes from a completed version."))
	return programme


@frappe.whitelist(methods=["POST"])  # stores the readiness result on the plan
def check_readiness(plan: str) -> dict:
	check_plan(plan, "read")
	t0 = time.time()
	result = _build(plan)
	issues = [i.as_dict() for i in result.issues]
	stats = {}
	if result.scenario is not None:
		try:
			issues += [i.as_dict() for i in run_preflight(result.scenario, result.section_reqs, plan_week(plan))]
		except Exception as e:
			issues.append({"level": "error", "code": "preflight_failed", "message": f"Readiness check failed: {e}", "sheet": "", "ref": ""})
		sc = result.scenario
		cm = {c.id: c for c in sc.courses}
		stats = {
			"sections": len(sc.sections),
			"sessions": sum(len(cm[s.course_id].theory_durations) + len(cm[s.course_id].lab_durations) for s in sc.sections),
			"cohorts": len(sc.cohorts),
			"faculty": len(sc.faculty),
			"rooms": len(sc.locations),
		}
	issues += _data_rules(plan)
	for o in overlapping_plans(plan):
		issues.append({"level": "warning", "code": "overlapping_plan", "sheet": "Rooms", "ref": o.name,
					   "message": _("Semester plan {0} ({1} to {2}) overlaps this one on the same campus. Rooms are shared: mark the rooms it uses as unavailable in Classrooms & labs.").format(o.plan_name, o.start_date, o.end_date)})  # fmt: skip
	pending = frappe.db.count("TT Change", {"plan": plan, "status": "Pending"})
	if pending:
		issues.append({"level": "warning", "code": "changes_not_verified", "sheet": "", "ref": "",
					   "message": _("{0} changes are waiting for verification; the timetable will use them as they are.").format(pending)})  # fmt: skip
	errors = sum(1 for i in issues if i["level"] == "error")
	warnings = sum(1 for i in issues if i["level"] == "warning")
	payload = {
		"ok": errors == 0,
		"errors": errors,
		"warnings": warnings,
		"issues": issues,
		"stats": stats,
		"checked_on": str(now_datetime()),
		"seconds": round(time.time() - t0, 1),
	}
	if frappe.has_permission("TT Plan", "write", plan):
		values = {"readiness": json.dumps(payload, default=str), "readiness_checked_on": now_datetime()}
		status = frappe.db.get_value("TT Plan", plan, "status")
		if status in ("Setup", "Ready"):
			values["status"] = "Ready" if payload["ok"] else "Setup"
		frappe.db.set_value("TT Plan", plan, values, update_modified=False)
	return payload


# --------------------------------------------------------------------------- generate


@frappe.whitelist(methods=["GET"])
def list_programmes(plan: str) -> list[dict]:
	"""The term's programmes with how many sections each takes part in (Generate: one programme)."""
	check_plan(plan)
	counts: dict[str, int] = {}
	for r in plan_rows(plan)["Sections"]:
		for pid in set(split_list(r.get("program_ids") or "", upper=True)):
			counts[pid] = counts.get(pid, 0) + 1
	rows = frappe.get_list("TT Programme", filters={"plan": plan}, fields=["program_id", "program_name"], order_by="program_id asc", limit_page_length=0)
	return [{**r, "sections": counts.get((r.program_id or "").upper(), 0)} for r in rows]


@frappe.whitelist(methods=["POST"])
def generate(
	plan: str,
	label: str | None = None,
	time_limit: int | None = None,
	hint_from: str | None = None,
	seed: int | None = None,
	notes: str | None = None,
	programme: str | None = None,
	keep_from: str | None = None,
) -> str:
	"""Queue a solver run. With `programme`, only that programme's sections are scheduled:
	alone (a programme draft), or with `keep_from`, holding every other programme's sessions
	where they are in that version (a complete timetable)."""
	check_plan(plan, "write")
	require_manager()
	if frappe.db.exists("TT Version", {"plan": plan, "run_status": ("in", ["Queued", "Running"])}):
		frappe.throw(_("A timetable is already being generated for this semester plan."))
	p = frappe.get_doc("TT Plan", plan)
	if p.status == "Finalised":
		frappe.throw(_("This semester plan is finalised. Reopen it to generate new versions."))

	programme = _check_programme(plan, programme, keep_from)
	result = _build(plan, None if keep_from else programme)
	if not result.ok:
		first = "; ".join(i.message for i in result.errors[:3])
		frappe.throw(_("Fix the data problems first ({0} errors): {1}").format(len(result.errors), first))
	# the APU workflow rules (required columns, scheduling types, Master Data) must pass before generating too
	rule_errors = [i for i in _data_rules(plan) if i["level"] == "error"]
	if rule_errors:
		first = "; ".join(i["message"] for i in rule_errors[:3])
		frappe.throw(
			_("Fix the data problems first ({0} errors, see Check & generate): {1}").format(len(rule_errors), first)
		)

	minutes = cint(time_limit) or cint(p.time_limit) or 30
	if not 1 <= minutes <= 600:
		frappe.throw(_("Time limit must be 1 to 600 minutes."))
	if hint_from:
		hv = check_version(hint_from)
		if hv.plan != plan:
			frappe.throw(_("The starting version belongs to another semester plan."))

	# switched-off preferences run with weight 0; the version records which were off
	off = set(split_list(p.get("preferences_off") or ""))
	weights = {k: 0 if k in off else cint(p.get(f)) for k, f in WEIGHT_MAP.items()}
	v = frappe.get_doc(
		{
			"doctype": "TT Version",
			"plan": plan,
			"version_label": (label or "").strip() or None,
			"source": "Generated",
			"run_status": "Queued",
			"approval_status": "Draft",
			"time_limit": minutes * 60,
			"seed": cint(seed) or None,
			"hint_from": hint_from or None,
			"programme": programme,
			"keep_from": keep_from or None,
			"weights": json.dumps({**weights, "weight_scale": runner.WEIGHT_SCALE, "preferences_off": sorted(off), "cross_term_overlap": cint(p.cross_term_overlap), "num_workers": cint(p.num_workers) or 8}),
			"notes": notes,
			"progress": json.dumps({"stage": "queued"}),
		}
	).insert()
	# The job is queued once this request commits, so the worker always finds the version.
	job_id = create_job_id(f"tt_generate::{v.name}")
	v.db_set("job_id", job_id, update_modified=False)
	frappe.enqueue(
		"timetable_app.api.scheduler.run_version",
		queue="long",
		timeout=minutes * 60 + 1800,
		version=v.name,
		job_id=job_id,
		deduplicate=True,
		enqueue_after_commit=True,
	)
	return v.name


def _progress(version: str, data: dict, commit: bool = True):
	data = {**data, "version": version, "at": time.time()}
	frappe.db.set_value("TT Version", version, "progress", json.dumps(data, default=str), update_modified=False)
	if commit:
		frappe.db.commit()
	# only to the version's room: the realtime server lets a browser join it if the user may read the version
	frappe.publish_realtime(PROGRESS_EVENT, data, doctype="TT Version", docname=version, after_commit=False)


def run_version(version: str):
	"""Background job: build the model, solve, store entries."""
	v = frappe.get_doc("TT Version", version)
	if v.run_status != "Queued":
		return
	if frappe.cache.get_value(_cancel_key(version)):
		_finish(v, "Cancelled", error="Cancelled before start.")
		return
	v.db_set({"run_status": "Running", "started_at": now_datetime()}, update_modified=False)
	_progress(version, {"stage": "building", "message": "Reading plan data"})
	try:
		cfg = loads(v.weights, {}) or {}
		result = _build(v.plan, None if v.keep_from else v.programme)
		if not result.ok:
			raise frappe.ValidationError("; ".join(i.message for i in result.errors[:5]))
		sc = result.scenario
		# what the run works on, shown on Check & generate while it runs
		info = {"data": {"sections": len(sc.sections), "cohorts": len(sc.cohorts), "faculty": len(sc.faculty), "rooms": len(sc.locations)}}
		_progress(version, {"stage": "building", "message": "Building the scheduling model", **info})
		weights = _version_weights(cfg)
		model, build_log = runner.quiet(runner.build_model, result.scenario, weights, bool(cfg.get("cross_term_overlap", 1)), result.section_reqs, plan_week(v.plan))
		proto = model.model.Proto()
		info["model"] = {"variables": len(proto.variables), "constraints": len(proto.constraints), "penalties": len(model.penalties)}

		if v.programme:
			info["programme"] = v.programme
		if v.keep_from:
			pinned, moved = _pin_other_programmes(model, v)
			info.update(kept=pinned, kept_moved=len(moved))
			if moved:
				build_log += f"\n[{len(moved)} sessions of other programmes could not be kept where they were and may move: {', '.join(moved[:50])}]"

		hint = loads(frappe.db.get_value("TT Version", v.hint_from, "hint"), None) if v.hint_from else None
		loaded, skipped = runner.apply_hint(model, hint)
		solve_start = time.time()
		info.update(hint_loaded=loaded, hint_skipped=skipped)
		_progress(version, {"stage": "solving", "message": "Searching for a timetable", "sessions": len(model.session_vars), "started": solve_start,
							"time_limit": v.time_limit, "elapsed": 0, **info})  # fmt: skip

		cancel_key = _cancel_key(version)

		def on_tick(snap):
			# runs in this (job) thread every few seconds while CP-SAT searches in its own threads
			_progress(version, {"stage": "solving", "message": "Improving the timetable" if snap["solutions"] else "Searching for a timetable",
								"time_limit": v.time_limit, "started": solve_start, "sessions": len(model.session_vars), **info, **snap})  # fmt: skip
			return bool(frappe.cache.get_value(cancel_key))

		res = runner.solve(
			model,
			time_limit=v.time_limit or 1800,
			seed=v.seed,
			num_workers=cint(cfg.get("num_workers")) or 8,
			on_tick=on_tick,
		)
		_ensure_db()  # a long search can outlive an idle database connection
		_progress(version, {"stage": "saving", "message": "Saving the timetable", "solutions": res.solutions_found, "objective": res.objective})
		log = "\n".join(x for x in (build_log[-20000:], res.log[-40000:]) if x)
		if res.entries:
			_save_entries(v, result.scenario, res.entries)
			_progress(version, {"stage": "checking", "message": "Checking the timetable for clashes", "solutions": res.solutions_found, "objective": res.objective, **info})
			_store_checks(v.name, v.plan)
		status = "Completed" if res.entries else ("Cancelled" if res.status == "CANCELLED" else "Failed")
		error = None
		if not res.entries:
			error = {
				"INFEASIBLE": "No timetable can satisfy all hard constraints. Review the readiness report."
				+ (" The kept timetable of the other programmes may itself have clashes, or leave no room for this programme." if v.keep_from else ""),
				"MODEL_INVALID": "The scheduling model is invalid.",
				"CANCELLED": "Cancelled.",
			}.get(res.status, "No timetable was found within the time limit. Try a longer time limit or start from an earlier version.")
		# a preference with weight 0 (switched off or set to 0) is not reported as missed
		violations = [x for x in res.violations if not (x.get("rule") in WEIGHT_MAP and not weights.get(x["rule"]))]
		frappe.db.set_value(
			"TT Version",
			version,
			{
				"solver_status": res.status,
				# Float columns are NOT NULL: a run without a timetable has no objective or bound
				"objective": res.objective or 0,
				"best_bound": res.best_bound or 0,
				"solutions_found": res.solutions_found,
				"wall_time": res.wall_time,
				"seed": res.seed,
				"violations": json.dumps(violations),
				"soft_issues": len(violations),
				"stats": json.dumps(res.stats),
				"hint": json.dumps(res.hint) if res.hint else None,
				"log": log,
			},
			update_modified=False,
		)
		_finish(frappe.get_doc("TT Version", version), status, error=error)
	except Exception as e:
		_ensure_db()
		frappe.db.rollback()
		_finish(frappe.get_doc("TT Version", version), "Failed", error=f"{e}\n\n{traceback.format_exc()}"[-20000:])
	finally:
		frappe.cache.delete_value(_cancel_key(version))


def _pin_other_programmes(model, v) -> tuple[int, list[str]]:
	"""Hold every session outside the run's programme where it is in the `keep_from` version."""
	mine = _programme_section_keys(v.plan, v.programme)
	spd = model.slots_per_day
	fixed = {
		e.session_key: (cint(e.day_index) * spd + cint(e.slot_index), e.room_id or "")
		for e in frappe.get_all(
			"TT Entry",
			filters={"version": v.keep_from},
			fields=["session_key", "section_key", "day_index", "slot_index", "room_id"],
			limit_page_length=0,
		)
		if e.section_key not in mine
	}
	pinned, moved = runner.pin_sessions(model, fixed)
	# sessions of other programmes the kept version has no entry for (e.g. added since) are scheduled freely too
	missing = [k for k, d in model.session_vars.items() if d["section"].id not in mine and k not in fixed]
	return pinned, moved + missing


def _ensure_db():
	"""Reconnect if the database dropped the connection (e.g. wait_timeout during a long solve)."""
	try:
		frappe.db.sql("select 1")
	except Exception:
		try:
			frappe.db.close()
		except Exception:
			pass
		frappe.db.connect()


def _finish(v, status: str, error: str | None = None):
	v.db_set({"run_status": status, "finished_at": now_datetime(), "error": error}, update_modified=True)
	if status == "Completed" and frappe.db.get_value("TT Plan", v.plan, "status") in ("Setup", "Ready"):
		frappe.db.set_value("TT Plan", v.plan, "status", "Generated", update_modified=False)
	frappe.db.commit()
	_progress(v.name, {"stage": "done", "run_status": status, "message": error or status})


def _save_entries(v, scenario, entries: list[dict]):
	sections = {s.id: s for s in scenario.sections}
	courses = {c.id: c for c in scenario.courses}
	rooms = {r.id: r for r in scenario.locations}
	frappe.db.delete("TT Entry", {"version": v.name})
	fields = ["name", "version", "plan", "session_key", "section_key", "course_code", "course_name", "category", "session_type",
			  "session_index", "day_index", "slot_index", "duration", "room_id", "room_name", "term_id", "is_manual", "faculty_ids",
			  "cohorts", "program_ids", "allowed_starts", "owner", "modified_by", "creation", "modified", "docstatus"]  # fmt: skip
	now, user = now_datetime(), frappe.session.user
	values = []
	for e in entries:
		sec = sections[e["section_key"]]
		course = courses[sec.course_id]
		room = rooms.get(e["room_id"])
		values.append((
			frappe.generate_hash(length=12), v.name, v.plan, e["session_key"], e["section_key"], course.id, course.name,
			sec.category_id, e["session_type"], e["session_index"], e["day_index"], e["slot_index"], e["duration"],
			e["room_id"] or "", room.name if room else "", e["term_id"], 0, ", ".join(sec.faculty_ids),
			", ".join(sec.eligible_cohorts), ", ".join(course.program_ids or []), json.dumps(e.get("allowed_starts") or []),
			user, user, now, now, 0,
		))  # fmt: skip
	frappe.db.bulk_insert("TT Entry", fields, values, chunk_size=500)
	frappe.db.set_value("TT Version", v.name, "entries_count", len(values), update_modified=False)


def _store_checks(version: str, plan: str) -> list[dict]:
	issues = check_entries(entry_dicts(version), build_context(plan))
	frappe.db.set_value("TT Version", version, {"checks": json.dumps(issues), "hard_issues": len(issues)}, update_modified=False)
	return issues


@frappe.whitelist(methods=["POST"])
def cancel(version: str):
	v = check_version(version, "write")
	require_manager()
	if v.run_status not in ("Queued", "Running"):
		frappe.throw(_("This version is not running."))
	frappe.cache.set_value(_cancel_key(version), 1, expires_in_sec=6 * 3600)
	if v.run_status == "Queued":
		# a queued job that never started (e.g. worker down) can be cancelled immediately
		job_id = frappe.db.get_value("TT Version", version, "job_id")
		try:
			from frappe.utils.background_jobs import get_job

			job = get_job(f"tt_generate::{version}") if not job_id else get_job(job_id)
			if job and job.get_status() in ("queued", "scheduled", "deferred"):
				job.cancel()
				_finish(frappe.get_doc("TT Version", version), "Cancelled", error="Cancelled before start.")
		except Exception:
			pass
	return "ok"


@frappe.whitelist()
def get_progress(version: str) -> dict:
	check_version(version)
	row = frappe.db.get_value("TT Version", version, ["run_status", "progress", "error", "solutions_found", "objective"], as_dict=True)
	return {**row, "progress": loads(row.progress, {})}


@frappe.whitelist(methods=["POST"])  # stores the checks on the version
def rerun_checks(version: str) -> list[dict]:
	v = check_version(version)
	return _store_checks(version, v.plan)


def mark_stale_runs():
	"""Scheduler: a version stuck in Running after its time limit + 1h is marked Failed (worker died)."""
	rows = frappe.get_all("TT Version", filters={"run_status": ("in", ["Queued", "Running"])}, fields=["name", "started_at", "time_limit", "creation"])
	now = now_datetime()
	for r in rows:
		started = r.started_at or r.creation
		if (now - started).total_seconds() > (r.time_limit or 1800) + 3600:
			_finish(frappe.get_doc("TT Version", r.name), "Failed", error="The generation job stopped unexpectedly (worker restarted?).")

