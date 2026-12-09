# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Admin QR scan page: change status, verify "Yes, it's done" / "Not done yet". Admins only.

Citizens and volunteers use /qr-view, which never shows admin controls."""
import importlib.util
import os

import frappe
from hasiruratha import api, web_context

no_cache = 1


def get_context(context):
	path = "/qr-admin?doctype=%s&name=%s" % (
		frappe.utils.quote(frappe.form_dict.get("doctype") or ""), frappe.utils.quote(frappe.form_dict.get("name") or ""))
	web_context.require_member(path)
	if not api._is_admin(frappe.session.user):
		frappe.local.flags.redirect_location = "/qr-view" + path[len("/qr-admin"):]
		raise frappe.Redirect

	spec = importlib.util.spec_from_file_location("hr_qr_view_page", os.path.join(os.path.dirname(__file__), "qr_view.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	context.console_mode = 1
	return mod.get_context(context)
