import frappe

from hasiruratha import web_context

no_cache = 1


def get_context(context):
	web_context.base(context, "trees", "All trees")
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/citizen-login?next=/all-trees"
		raise frappe.Redirect
	context.is_volunteer = bool(frappe.db.get_value("HR Volunteer", {"user": frappe.session.user, "active": 1}, "name"))
