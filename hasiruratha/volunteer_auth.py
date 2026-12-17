# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""
Volunteer accounts.

* Sign up (/volunteer-signup): name, mobile, email, Door/Cross/Main, road, area, pin code and zone
  are all required. The email is confirmed with a one-time code and the volunteer chooses a password.
  A signed-in citizen can upgrade: the same account keeps its requests. The volunteer is inactive
  until an admin approves the HR Application (HR Application form -> Approve).
* Sign in (/volunteer-login): mobile number + password (admins use the same screen), or an approved volunteer
  can ask for a 6-digit code by email instead.
* Forgot / set password (/volunteer-reset): code sent to the volunteer's email. Volunteers who were
  added by an admin (or imported) and never had a password use the same screen to set one.
"""
import re
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, validate_email_address
from frappe.utils.password import update_password

from hasiruratha import api, citizen_api, citizen_auth, otp, zones

MIN_PASSWORD = 8
AVAILABILITY = ("Weekday mornings", "Weekend mornings", "Weekday evenings", "Saturdays", "Sundays", "Flexible")
PLACEHOLDER_EMAIL = re.compile(r"@volunteer\.hasiruratha\.local$")


# ───────────────────────────── helpers ─────────────────────────────
def _users_with_mobile(mobile10):
	out = []
	for u in frappe.get_all("User", {"mobile_no": ["like", "%" + mobile10]}, ["name", "mobile_no"]):
		if api._last10(u.mobile_no) == mobile10 and not u.name.endswith("@" + citizen_auth.PLACEHOLDER_DOMAIN):
			out.append(u.name)
	return out


def _release_placeholder_mobile(mobile10):
	"""mobile_no is unique in Frappe: a phone-only citizen account gives the number up when a real account needs it."""
	for u in frappe.get_all("User", {"mobile_no": ["like", "%" + mobile10]}, ["name", "mobile_no"]):
		if api._last10(u.mobile_no) == mobile10 and u.name.endswith("@" + citizen_auth.PLACEHOLDER_DOMAIN):
			frappe.db.set_value("User", u.name, "mobile_no", None)


def _check_password(pwd):
	pwd = pwd or ""
	if len(pwd) < MIN_PASSWORD:
		frappe.throw(_("Please choose a password of at least {0} characters").format(MIN_PASSWORD))
	if pwd.isdigit() or pwd.lower() == pwd and pwd.isalpha():
		frappe.throw(_("Please mix letters with numbers or symbols in the password"))
	return pwd


def _account_for(mobile10):
	"""User account that a volunteer/admin signs in with, found by mobile number."""
	users = _users_with_mobile(mobile10)
	vol = api._find_volunteer(mobile10)
	if vol and vol.user and frappe.db.exists("User", vol.user):
		if vol.user not in users:
			users.insert(0, vol.user)
	if not users:
		return None, vol
	# prefer the account linked to the volunteer record, then a privileged one
	users.sort(key=lambda u: (u != (vol.user if vol else None), not (api.PRIVILEGED & set(frappe.get_roles(u)))))
	return users[0], vol


# ───────────────────────────── sign up ─────────────────────────────
def _signup_session():
	"""Signed-in user for sign-up. A phone-only citizen (made-up email) counts as a guest: the real email is typed and confirmed."""
	u = frappe.session.user
	return "Guest" if u == "Guest" or u.endswith("@" + citizen_auth.PLACEHOLDER_DOMAIN) else u


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=3600)
def signup_start(full_name=None, mobile=None, email=None, address=None, road=None, area=None, pincode=None,
                 zone=None, reason=None, interests=None, availability=None, consent=0, new_zone=None):
	me = _signup_session()
	if me != "Guest":
		if api.PRIVILEGED & set(frappe.get_roles(me)):
			frappe.throw(_("You are signed in as an admin. Sign out first."))
		mobile = mobile or frappe.db.get_value("User", me, "mobile_no")
		email = email or me
	mobile10, email = citizen_auth._clean(mobile, email)
	p = frappe._dict(full_name=(full_name or "").strip()[:60], address=(address or "").strip()[:200],
	                 road=(road or "").strip()[:140], area=(area or "").strip()[:140], pincode=api._digits(pincode),
	                 zone=zone, reason=(reason or "").strip()[:500], mobile=mobile10, email=email,
	                 interests=(interests or "").strip()[:300], availability=availability if availability in AVAILABILITY else None,
	                 new_zone=(new_zone or "").strip()[:60] if zone == "__new__" else "")
	if not cint(consent):
		frappe.throw(_("Please agree to how we use your details"))
	by_pin = zones.zone_for_pincode(p.pincode)      # the pin code decides the zone when a zone lists it
	if by_pin:
		p.zone, p.new_zone = by_pin, ""
	missing = [label for label, v in (("name", p.full_name), ("Door no / Cross / Main", p.address), ("road", p.road),
	                                  ("area", p.area), ("zone", p.zone if p.zone != "__new__" else p.new_zone)) if not v]
	if missing:
		frappe.throw(_("Please fill in: {0}").format(", ".join(missing)))
	if len(p.pincode) != 6:
		frappe.throw(_("Please enter the 6-digit pin code"))
	if p.zone != "__new__" and not frappe.db.exists("HR Zone", p.zone):
		frappe.throw(_("Please choose your zone"))

	vol = api._find_volunteer(mobile10)
	if vol and cint(vol.active):
		frappe.throw(_("This mobile number already belongs to volunteer {0}. Please use Volunteer sign in: we email you a code.").format(vol.name))
	if me == "Guest":
		user = frappe.db.get_value("User", {"email": email}, "name")
		if user:
			if api.PRIVILEGED & set(frappe.get_roles(user)):
				frappe.throw(_("This email cannot be used here. Please use a different email."))
			mine = frappe.db.get_value("HR Volunteer", {"user": user}, ["name", "active"], as_dict=True)
			if mine and cint(mine.active):
				frappe.throw(_("This email already belongs to volunteer {0}. Please use Volunteer sign in: we email you a code.").format(mine.name))
			if mine:
				frappe.throw(_("Your application ({0}) is already with us and waiting for approval.").format(mine.name))
			# the email code proves the email is theirs, so a new mobile number is fine as long as nobody else holds it
			if [u for u in _users_with_mobile(mobile10) if u != user]:
				frappe.throw(_("This mobile number is already registered with another email. Please use that email, or sign in."))
		else:
			other = [u for u in _users_with_mobile(mobile10) if u != email]
			if other:
				frappe.throw(_("This mobile number is already registered with {0}. Use that email, or sign in.").format(
					citizen_auth._mask(frappe.db.get_value("User", other[0], "email") or other[0])))
	elif api._last10(frappe.db.get_value("User", me, "mobile_no")) != mobile10 or email != me:
		frappe.throw(_("Please use the mobile number and email you signed in with."))

	otp.send_code("volunteer_signup", email, email, dict(p), subject=_("Confirm your Hasiru Ratha volunteer sign-up"))
	return {"success": True, "sent_to": citizen_auth._mask(email)}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=3600)
def signup_verify(email=None, code=None, password=None):
	email = (email or "").strip().lower()
	pwd = _check_password(password) if (password or "").strip() else None     # a password is optional: volunteers sign in with a code
	p = otp.check_code("volunteer_signup", email, code, consume=False)        # kept until the sign-up has worked, so a retry never says "expired"
	if p.zone == "__new__":
		# the email is confirmed now, so it is safe to add the zone the volunteer named (zones.py)
		p.zone = zones.create_zone(p.get("new_zone"), "a volunteer sign-up") or "Z-OUT-001"
	user = frappe.db.get_value("User", {"email": email}, "name")
	if user and api.PRIVILEGED & set(frappe.get_roles(user)):
		frappe.throw(_("This email cannot be used here."))
	if not user:
		if [u for u in _users_with_mobile(p.mobile) if u != email]:
			frappe.throw(_("This mobile number is already registered with another email. Please use that email, or sign in."))
		_release_placeholder_mobile(p.mobile)
		frappe.get_doc({
			"doctype": "User", "email": email, "first_name": p.full_name, "mobile_no": p.mobile, "enabled": 1,
			"user_type": "Website User", "send_welcome_email": 0, "new_password": secrets.token_urlsafe(24),
			"roles": [{"role": citizen_auth.CITIZEN_ROLE}],
		}).insert(ignore_permissions=True)
		user = email
	elif api._last10(frappe.db.get_value("User", user, "mobile_no")) != api._last10(p.mobile):
		# an existing citizen account joins as a volunteer with a new mobile number: keep the account, update the number
		if [u for u in _users_with_mobile(p.mobile) if u != user]:
			frappe.throw(_("This mobile number is already registered with another email. Please use that email, or sign in."))
		_release_placeholder_mobile(p.mobile)
		frappe.db.set_value("User", user, "mobile_no", p.mobile)
	if pwd:
		update_password(user, pwd)
	vol = api._find_volunteer(p.mobile)
	if vol and not vol.user:
		# volunteer added by an admin / imported: link this account to it
		frappe.db.set_value("HR Volunteer", vol.name, {"user": user, "email": email})
	res = citizen_api.apply_core(user, email, p.area, p.reason, None, {
		"full_name": p.full_name, "mobile": p.mobile, "address": p.address, "road": p.road,
		"pincode": p.pincode, "zone": p.zone})
	vol_name = res.get("volunteer") or frappe.db.get_value("HR Volunteer", {"user": user}, "name")
	if vol_name:
		frappe.db.set_value("HR Volunteer", vol_name, {"address": p.address, "road": p.road, "area": p.area,
		                                               "pincode": p.pincode, "primary_zone_id": p.zone,
		                                               "interests": p.get("interests"), "availability": p.get("availability"),
		                                               "consent_given": 1})
	if _signup_session() == "Guest":
		frappe.local.login_manager.login_as(user)
	otp.consume("volunteer_signup", email)
	return {"success": True, "approved": bool(res.get("already")), "pending": not res.get("already"), "volunteer_id": vol_name}


# ───────────────────────────── sign in ─────────────────────────────
@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=300)
def login(mobile=None, password=None):
	"""`mobile` may also be an email address (admins often have no mobile number on their account)."""
	ident = (mobile or "").strip()
	generic = _("Mobile number / email or password is not correct.")
	if "@" in ident:
		user = frappe.db.get_value("User", {"email": ident.lower(), "enabled": 1}, "name")
		vol = frappe.db.get_value("HR Volunteer", {"user": user}, ["name", "active", "user", "volunteer_name"],
		                          as_dict=True) if user else None
		if not password:
			return {"success": False, "error": _("Enter your password.")}
	else:
		mobile10 = api._last10(ident)
		if len(mobile10) < 10 or not password:
			return {"success": False, "error": _("Enter your mobile number (or email) and password.")}
		user, vol = _account_for(mobile10)
	if not user:
		if vol:
			return {"success": False, "need_password": True,
			        "error": _("You have not set a password yet. Tap “Forgot or set password”.")}
		return {"success": False, "error": generic}
	try:
		frappe.local.login_manager.authenticate(user=user, pwd=password)
	except frappe.AuthenticationError:
		return {"success": False, "error": generic}
	except frappe.SecurityException:
		return {"success": False, "error": _("Too many attempts. Please wait a few minutes.")}
	roles = set(frappe.get_roles(user))
	is_admin = bool(api.PRIVILEGED & roles)
	if not is_admin and api.VOLUNTEER_ROLE not in roles:
		if frappe.db.get_value("HR Volunteer", {"user": user}, "name"):
			return {"success": False, "error": _("Thank you for signing up! An admin still has to approve you. We will email you.")}
		return {"success": False, "error": _("This account is not a volunteer account. Citizens raise requests at /request.")}
	if vol and not cint(vol.active) and not is_admin:
		return {"success": False, "error": _("Your volunteer account is inactive. Please contact the Hasiru Ratha team.")}
	frappe.local.login_manager.post_login()
	frappe.form_dict.pop("password", None)
	return {"success": True, "is_admin": is_admin}


# ───────────────────────────── sign in with an email code ─────────────────────────────
VOL_FIELDS = ["name", "volunteer_name", "email", "phone", "active", "user"]


def _volunteer_for(ident):
	"""(key for the code, HR Volunteer row or None) from a mobile number or an email."""
	ident = (ident or "").strip()
	if "@" in ident:
		email = ident.lower()
		if not validate_email_address(email):
			frappe.throw(_("Enter a valid mobile number or email address."))
		vol = frappe.db.get_value("HR Volunteer", {"email": email}, VOL_FIELDS, as_dict=True)
		if not vol:
			user = frappe.db.get_value("User", {"email": email}, "name")
			vol = frappe.db.get_value("HR Volunteer", {"user": user}, VOL_FIELDS, as_dict=True) if user else None
		return email, vol
	m = api._last10(ident)
	if len(m) < 10:
		frappe.throw(_("Enter a valid mobile number or email address."))
	found = api._find_volunteer(m)
	return m, (frappe.db.get_value("HR Volunteer", found.name, VOL_FIELDS, as_dict=True) if found else None)


def _volunteer_email(vol):
	"""Where the code goes: the account's email, else the email on the volunteer record."""
	mail = (frappe.db.get_value("User", vol.user, "email") if vol.user else "") or vol.email or ""
	return mail.strip().lower()


def _volunteer_user(vol):
	"""The Website User of this volunteer. Volunteers added by an admin or imported have none yet: it is made now."""
	email = _volunteer_email(vol)
	user = vol.user or frappe.db.get_value("User", {"email": email}, "name")
	if user:
		if api.PRIVILEGED & set(frappe.get_roles(user)):
			frappe.throw(_("Admins sign in with their password on the normal login page."))
		if not cint(frappe.db.get_value("User", user, "enabled")):
			frappe.throw(_("This account is disabled. Please contact Hasiru Ratha."))
	else:
		m = api._last10(vol.phone)
		frappe.get_doc({
			"doctype": "User", "email": email, "first_name": vol.volunteer_name or "Volunteer", "enabled": 1,
			"user_type": "Website User", "send_welcome_email": 0, "new_password": secrets.token_urlsafe(24),
			"mobile_no": m if m and not _users_with_mobile(m) else None, "roles": [{"role": api.VOLUNTEER_ROLE}],
		}).insert(ignore_permissions=True)
		user = email
	if api.VOLUNTEER_ROLE not in frappe.get_roles(user):
		frappe.get_doc("User", user).add_roles(api.VOLUNTEER_ROLE)
	if vol.user != user:
		frappe.db.set_value("HR Volunteer", vol.name, "user", user)
	return user


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=600)
def login_code_start(identifier=None, email=None):
	"""Volunteer sign-in: type your mobile number or email, get a 6-digit code at the email on your volunteer record."""
	key, vol = _volunteer_for(identifier or email)
	if not vol or not cint(vol.active):
		frappe.throw(_("We could not find an active volunteer with that mobile number or email. New here? Use Become a volunteer."))
	to = _volunteer_email(vol)
	if not validate_email_address(to):
		frappe.throw(_("Your volunteer record has no email address yet. Please ask the Hasiru Ratha admin to add it."))
	otp.send_code("volunteer_login", key, to, {"vol": vol.name}, subject=_("Your Hasiru Ratha sign-in code"))
	return {"success": True, "sent_to": citizen_auth._mask(to)}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=600)
def login_code_verify(identifier=None, code=None, email=None):
	key, _vol = _volunteer_for(identifier or email)
	data = otp.check_code("volunteer_login", key, code, consume=False)
	vol = frappe.db.get_value("HR Volunteer", data.get("vol"), VOL_FIELDS, as_dict=True)
	if not vol or not cint(vol.active):
		frappe.throw(_("This is not an approved volunteer account."))
	user = _volunteer_user(vol)
	frappe.local.login_manager.login_as(user)
	otp.consume("volunteer_login", key)
	return {"success": True}


# ───────────────────────────── forgot / set password ─────────────────────────────
def _is_admin_account(user, mobile10):
	"""Never let the volunteer reset touch an admin account (enabled or disabled) with this number."""
	users = set(_users_with_mobile(mobile10)) | ({user} if user else set())
	users |= set(u for u in frappe.get_all("User", {"mobile_no": ["like", "%" + mobile10], "enabled": 0}, pluck="name")
	             if api._last10(frappe.db.get_value("User", u, "mobile_no")) == mobile10)
	return any(api.PRIVILEGED & set(frappe.get_roles(u)) for u in users)


def _reset_target(mobile10):
	user, vol = _account_for(mobile10)
	email = None
	if user and not PLACEHOLDER_EMAIL.search(user):
		email = frappe.db.get_value("User", user, "email")
	elif vol:
		email = (frappe.db.get_value("HR Volunteer", vol.name, "email") or "").strip().lower() or None
	return user, vol, email


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=900)
def reset_start(mobile=None):
	mobile10 = api._last10(mobile)
	if len(mobile10) < 10:
		frappe.throw(_("Please enter your 10-digit mobile number"))
	user, vol, email = _reset_target(mobile10)
	if not (user or vol):
		return {"success": False, "error": _("We could not find a volunteer with this mobile number.")}
	if _is_admin_account(user, mobile10):
		return {"success": False, "error": _("Admins reset their password at /login → Forgot password.")}
	if not email or not validate_email_address(email):
		return {"success": False, "error": _("We do not have an email for this number. Please ask an admin to add your email.")}
	otp.send_code("volunteer_reset", mobile10, email, {"email": email}, subject=_("Reset your Hasiru Ratha password"))
	return {"success": True, "sent_to": citizen_auth._mask(email)}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=900)
def reset_verify(mobile=None, code=None, password=None):
	mobile10 = api._last10(mobile)
	pwd = _check_password(password)
	data = otp.check_code("volunteer_reset", mobile10, code)
	user, vol, email = _reset_target(mobile10)
	if _is_admin_account(user, mobile10):
		frappe.throw(_("Admins reset their password at /login → Forgot password."))
	if (not user or PLACEHOLDER_EMAIL.search(user)) and not vol:
		frappe.throw(_("We could not find a volunteer with this mobile number."))
	if not user or PLACEHOLDER_EMAIL.search(user):
		# volunteer added by an admin / imported (or from the old mobile-only sign-in): give them a
		# real account on the email we just confirmed, and retire the placeholder one
		if frappe.db.exists("User", data.email):
			frappe.throw(_("This email already belongs to another account. Please contact the Hasiru Ratha team."))
		frappe.get_doc({
			"doctype": "User", "email": data.email, "first_name": vol.volunteer_name or "Volunteer", "mobile_no": mobile10,
			"enabled": 1, "user_type": "Website User", "send_welcome_email": 0, "new_password": secrets.token_urlsafe(24),
			"roles": [{"role": api.VOLUNTEER_ROLE}] if cint(vol.active) else [],
		}).insert(ignore_permissions=True)
		if user:
			frappe.db.set_value("User", user, "enabled", 0)
		user = data.email
		frappe.db.set_value("HR Volunteer", vol.name, "user", user)
	update_password(user, pwd)
	return {"success": True}
