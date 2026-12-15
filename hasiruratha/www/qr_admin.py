# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Admin QR scan page: change status, verify "Yes, it's done" / "Not done yet". Admins only.

Citizens and volunteers use /qr-view, which never shows admin controls.

qr-admin.html is a full copy of qr-view.html (no {% extends %} on another www page, which is what
made this page fail with "500: There was an error building this page")."""
import importlib.util
import os

import frappe
from hasiruratha import api, web_context

no_cache = 1


def _load_qr_view():
	spec = importlib.util.spec_from_file_location("hr_qr_view_page", os.path.join(os.path.dirname(__file__), "qr_view.py"))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def get_context(context):
	path = "/qr-admin?doctype=%s&name=%s" % (
		frappe.utils.quote(frappe.form_dict.get("doctype") or ""), frappe.utils.quote(frappe.form_dict.get("name") or ""))
	web_context.require_member(path)
	if not api._is_admin(frappe.session.user):
		frappe.local.flags.redirect_location = "/qr-view" + path[len("/qr-admin"):]
		raise frappe.Redirect

	context.console_mode = 1
	try:
		return _load_qr_view().get_context(context)
	except frappe.Redirect:
		raise
	except Exception:
		# keep the real traceback in Error Log, and show a readable page instead of a bare 500
		frappe.log_error(title="Hasiru Ratha QR admin page failed")
		context.found = False
		context.rec_doctype = frappe.form_dict.get("doctype") or ""
		context.record_name = frappe.form_dict.get("name") or ""
		context.reason = ("This record could not be opened. The details are in Error Log "
		                  "(search 'Hasiru Ratha QR admin page failed').")
		return context
