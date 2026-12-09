import frappe
def run(): print(frappe.db.get_value("TT Version", "r8qc9obg4q", ["run_status", "progress"])[0], (frappe.db.get_value("TT Version", "r8qc9obg4q", "progress") or "")[:200])
