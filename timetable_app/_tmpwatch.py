import frappe
def run():
    v = frappe.db.get_value("TT Version", "r8qc9obg4q", ["run_status", "solver_status", "objective", "hard_issues", "soft_issues", "entries_count", "wall_time", "error"], as_dict=True)
    print("STATUS", v)
