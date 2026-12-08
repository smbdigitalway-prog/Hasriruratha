"""Remove the retired HR Volunteer Request doctype and everything that pointed at it.

It only held what the old /become-a-volunteer form saved. Every such submission already created an HR Volunteer and an
HR Application, so nothing is lost. The old web form, its Kanban board, number cards and workspace shortcut go with it.
"""
import frappe

DT = "HR Volunteer Request"


def execute():
	if not frappe.db.exists("DocType", DT):
		return
	for wf in frappe.get_all("Web Form", {"doc_type": DT}, pluck="name"):
		frappe.delete_doc("Web Form", wf, force=True, ignore_permissions=True)
	for kb in frappe.get_all("Kanban Board", {"reference_doctype": DT}, pluck="name"):
		frappe.delete_doc("Kanban Board", kb, force=True, ignore_permissions=True)
	for nc in frappe.get_all("Number Card", {"document_type": DT}, pluck="name"):
		frappe.delete_doc("Number Card", nc, force=True, ignore_permissions=True)
	frappe.db.delete("Workspace Shortcut", {"link_to": DT})
	frappe.delete_doc("DocType", DT, force=True, ignore_permissions=True)
	frappe.clear_cache()
