"""Checks that a citizen's QR pages show only their own records and never visits / tasks.

Run on a dev bench:  paste into `bench --site <site> console` and call run()
Creates and removes its own records.
"""
import frappe

from hasiruratha import qr


def run():
	frappe.set_user("Administrator")
	out = []

	def check(name, ok):
		out.append(("PASS" if ok else "FAIL", name))

	def make_user(email):
		u = frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0,
		                    "roles": [{"role": "HR Citizen"}]}).insert(ignore_permissions=True)
		return u.name

	a, b = make_user("qr-citizen-a@example.com"), make_user("qr-citizen-b@example.com")
	made = []
	try:
		frappe.set_user(a)
		planting = frappe.get_doc({"doctype": "HR Citizen Planting", "number_of_trees": 1, "road": "QR Test Road",
		                           "area": "QR Test Area"}).insert(ignore_permissions=True)
		report = frappe.get_doc({"doctype": "HR Citizen Report", "issue_type": "Watering", "road": "QR Test Road",
		                         "area": "QR Test Area"}).insert(ignore_permissions=True)
		frappe.set_user("Administrator")
		made = [("HR Citizen Planting", planting.name), ("HR Citizen Report", report.name)]
		visit = frappe.get_doc({"doctype": "HR Visit", "status": "Planned"}).insert(ignore_permissions=True)
		made.append(("HR Visit", visit.name))

		pl, rp, vs = (frappe.get_doc(*m) for m in made)
		check("owner sees own planting", qr.viewer("HR Citizen Planting", pl, a) == "owner")
		check("owner sees own report", qr.viewer("HR Citizen Report", rp, a) == "owner")
		check("other citizen cannot open someone else's planting", qr.viewer("HR Citizen Planting", pl, b) == "none")
		check("other citizen cannot open someone else's report", qr.viewer("HR Citizen Report", rp, b) == "none")
		check("visitor cannot open a planting", qr.viewer("HR Citizen Planting", pl, "Guest") == "none")
		check("citizen never sees a visit", qr.viewer("HR Visit", vs, a) == "none")
		check("visitor never sees a visit", qr.viewer("HR Visit", vs, "Guest") == "none")
		check("admin sees everything", qr.viewer("HR Visit", vs, "Administrator") == "admin")
		check("visit is not a public / citizen record", "HR Visit" not in qr.PUBLIC_DOCTYPES | qr.CITIZEN_DOCTYPES)
		check("citizen view hides internal fields", "admin_notes" not in {f for f, _ in qr.CITIZEN_VIEW["HR Citizen Planting"]["fields"]})
		info = qr.citizen_qr("HR Citizen Report", rp.name)
		check("citizen QR link points at /qr-view", "/qr-view?doctype=HR%20Citizen%20Report" in info["qr_url"])
	finally:
		frappe.set_user("Administrator")
		for dt, nm in made:
			frappe.delete_doc(dt, nm, force=1)
		for u in (a, b):
			frappe.delete_doc("User", u, force=1)
		frappe.db.commit()

	for line in out:
		print(*line)
	return out
