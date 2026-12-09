# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Printable QR label for a Hasiru Ratha record."""
import frappe
from hasiruratha import qr, web_context
from hasiruratha.qr import FLOW, QR_DOCTYPES, qr_label_url, qr_view_url

no_cache = 1


def get_context(context):
	doctype, name, reason = qr.resolve_record()

	web_context.require_member("/record-qr?doctype=%s&name=%s" % (frappe.utils.quote(doctype or ""), frappe.utils.quote(name or "")))
	web_context.base(context, "record-qr", "QR label")

	# set after base(), under a new name, so nothing can overwrite it
	context.qr_ok = False
	context.reason = reason
	context.rec_doctype = doctype or ""
	context.rec_name = name or ""
	context.doctype_choices = sorted(QR_DOCTYPES)
	# opened with no record at all (e.g. from a menu): show a small picker instead of a dead end
	context.show_picker = not doctype and not name and not frappe.form_dict.get("doctype")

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
