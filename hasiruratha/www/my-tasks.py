import frappe

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.throw("Please log in to see your tasks", frappe.PermissionError)
    context.no_cache = 1
    context.title = "My tasks"
