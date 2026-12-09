"""Checks for QR status updates and admin verification.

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

	def throws(fn, **kw):
		try:
			fn(**kw)
			return False
		except Exception:
			return True

	vol = frappe.get_doc({"doctype": "HR Volunteer", "volunteer_id": "QRT-VOL", "volunteer_name": "QR Test", "active": 1,
	                      "phone": "9000000001", "email": "qr-test@example.com"}).insert(ignore_permissions=True)
	task = frappe.get_doc({"doctype": "HR Volunteer Task", "task_type": "Tree care", "title": "QR test task",
	                       "volunteer_id": vol.name, "volunteer_name": vol.volunteer_name, "status": "Assigned"}).insert(ignore_permissions=True)
	try:
		p = qr.panel("HR Volunteer Task", task.name, console=True)
		check("admin sees admin panel", p["mode"] == "admin" and "Done" in p["choices"])
		check("not awaiting yet", not p["awaiting"])

		# volunteer finishes -> awaiting verification
		frappe.db.set_value("HR Volunteer Task", task.name, {"status": "Done", "verified": 0})
		check("Done task awaits verification", qr.panel("HR Volunteer Task", task.name)["awaiting"])

		r = qr.verify("HR Volunteer Task", task.name, approve=1)
		check("admin verify marks verified", r["verified"] == 1)
		check("verified is no longer awaiting", not qr.panel("HR Volunteer Task", task.name)["awaiting"])
		check("verify twice is refused", throws(qr.verify, doctype="HR Volunteer Task", name=task.name, approve=1))

		frappe.db.set_value("HR Volunteer Task", task.name, {"status": "Done", "verified": 0})
		r = qr.verify("HR Volunteer Task", task.name, approve=0, note="Not watered")
		check("not-done sends the task back", r["status"] == "Assigned")

		check("unknown doctype refused", throws(qr.set_status, doctype="HR Volunteer", name=vol.name, status="X"))
		check("bad status refused", throws(qr.set_status, doctype="HR Volunteer Task", name=task.name, status="Nonsense"))
	finally:
		frappe.delete_doc("HR Volunteer Task", task.name, force=1)
		frappe.delete_doc("HR Volunteer", vol.name, force=1)
		frappe.db.commit()

	for line in out:
		print(*line)
	return out
