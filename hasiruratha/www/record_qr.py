# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Printable QR label for a Hasiru Ratha record.

Volunteers and admins may print any label. A citizen may print the label of their own tree, planting,
report or request only.
"""
import frappe
from hasiruratha import api, qr, web_context
from hasiruratha.qr import FLOW, QR_DOCTYPES, qr_label_url, qr_view_url

no_cache = 1


def get_context(context):
	doctype, name, reason = qr.resolve_record()
	path = "/record-qr?doctype=%s&name=%s" % (frappe.utils.quote(doctype or ""), frappe.utils.quote(name or ""))
	user = frappe.session.user
	is_member = user != "Guest" and api._is_member(user)

	if not is_member:
		# a citizen may only open the label of their own record; visitors sign in first
		if user == "Guest":
			frappe.local.flags.redirect_location = "/citizen-login?redirect-to=" + frappe.utils.quote(path, safe="")
			raise frappe.Redirect
		if doctype and name and not reason and qr.is_owner(doctype, frappe.get_doc(doctype, name)):
			pass
		else:
			web_context.base(context, "record-qr", "QR label")
			context.qr_ok, context.show_picker, context.doctype_choices = False, False, []
			context.rec_doctype = context.rec_name = ""
			context.reason = reason or "This QR label belongs to someone else's record."
			return context

	web_context.base(context, "record-qr", "QR label")

	# set after base(), under a new name, so nothing can overwrite it
	context.qr_ok = False
	context.reason = reason
	context.rec_doctype = doctype or ""
	context.rec_name = name or ""
	context.doctype_choices = sorted(QR_DOCTYPES) if is_member else []
	# opened with no record at all (e.g. from a menu): show a small picker instead of a dead end (volunteers / admins only)
	context.show_picker = is_member and not doctype and not name and not frappe.form_dict.get("doctype")
	context.is_member = is_member

	if reason:
		return context

	# the heading is a nicety: the QR itself never depends on it
	heading = name
	try:
		field = FLOW.get(doctype, {}).get("title")
		if field:
			heading = frappe.db.get_value(doctype, name, field) or name
	except Exception:
		frappe.log_error(title="Hasiru Ratha: QR label heading")

	context.heading = heading
	context.qr_url = qr_view_url(doctype, name)
	context.print_url = qr_label_url(doctype, name)
	context.qr_ok = True
	return context
