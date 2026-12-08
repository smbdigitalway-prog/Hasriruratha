# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Printable QR label for a Hasiru Ratha record."""
import frappe
from hasiruratha import api, web_context
from hasiruratha.qr import QR_DOCTYPES, qr_label_url, qr_view_url

no_cache = 1


def get_context(context):
	doctype = frappe.form_dict.get("doctype")
	name = frappe.form_dict.get("name")
	context.doctype = doctype
	context.record_name = name
	context.found = False

	web_context.require_member("/record-qr?doctype=%s&name=%s" % (doctype, name))
	web_context.base(context, "record-qr", "QR label")

	if doctype not in QR_DOCTYPES or not name or not frappe.db.exists(doctype, name):
		return context

	title_field = {
		"HR Tree": "tree_id",
		"HR Visit": "visit_id",
		"HR Tree Report": "report_id",
		"HR Volunteer Task": "title",
		"HR Volunteer": "volunteer_name",
		"HR Care Log": "activity",
		"HR Citizen Planting": "citizen_name",
		"HR Site": "site_name",
	}.get(doctype)

	row = frappe.db.get_value(doctype, name, [title_field] if title_field else [], as_dict=True)
	if not row:
		return context

	context.found = True
	context.heading = row.get(title_field) or name
	context.qr_url = qr_view_url(doctype, name)
	context.print_url = qr_label_url(doctype, name)
	return context
