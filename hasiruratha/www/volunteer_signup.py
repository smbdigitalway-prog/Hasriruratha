import re

import frappe

from hasiruratha import api, citizen_auth, web_context

no_cache = 1


def get_context(context):
	web_context.base(context, "volunteer", "Become a volunteer")
	user = frappe.session.user
	context.is_admin = user != "Guest" and bool(api.PRIVILEGED & set(frappe.get_roles(user)))
	if user != "Guest" and not context.is_admin:
		context.me_name = frappe.utils.get_fullname(user)
		email = frappe.db.get_value("User", user, "email") or user
		mobile = frappe.db.get_value("User", user, "mobile_no") or ""
		if email.endswith("@" + citizen_auth.PLACEHOLDER_DOMAIN):
			# a citizen who signed in with a phone number only: the email is made up, so ask for the real one
			m = re.match(r"v?(\d{10})@", email)
			context.me_email, context.me_mobile = "", ""
			context.pre_mobile = mobile or (m.group(1) if m else "")
		else:
			context.me_email, context.me_mobile = email, mobile
