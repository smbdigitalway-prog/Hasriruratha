"""Own login for Hasiru Ratha (not Frappe's /login screen).

Citizens   : type a mobile number or an email (soft login, no code), as in sir's requirements.
Volunteers : an approved volunteer gets a 6-digit code by email and enters it (needs an Email Account on the site).
Both get a normal Frappe *Website User* behind the scenes (so Web Forms, "My reports" etc. keep working),
but they can never open the Desk, and a full account (System User / Administrator) can never be logged into from here.
"""
import hashlib
import hmac
import re
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import validate_email_address

from hasiruratha.hasiruratha.page.hr_console import hr_volunteers as hv

CITIZEN_ROLE = "HR Citizen Login"
VOLUNTEER_ROLE = "HR Volunteer Login"
PHONE_DOMAIN = "citizens.hasiruratha.invalid"
CODE_MINUTES, MAX_TRIES = 10, 5


def _phone(s):
	d = re.sub(r"\D", "", s or "")
	return d[-10:] if len(d) >= 10 else ""


def _ensure_role(role):
	if not frappe.db.exists("Role", role):
		frappe.get_doc(dict(doctype="Role", role_name=role, desk_access=0)).insert(ignore_permissions=True)


def _volunteer(email="", phone=""):
	"""The active HR Volunteer with this email / mobile, if any."""
	for v in hv._volunteers():
		if email and (v["_email"] or "").strip().lower() == email:
			return v
		if phone and _phone(v["_mobile"]) == phone:
			return v
	return None


def _user_for(email, role, full_name="", phone="", proven=False):
	"""Existing or new Website User. `proven` = the person already proved the email (code), so an old Website User may be reused."""
	if email in ("administrator", "guest"):
		frappe.throw(_("This email cannot be used here."))
	_ensure_role(role)
	name = frappe.db.get_value("User", {"email": email}, "name")
	if name:
		u = frappe.get_doc("User", name)
		has_role = any(r.role == role for r in u.roles)
		if u.user_type != "Website User" or not u.enabled or not (has_role or proven):
			frappe.throw(_("This email already has a full account. Please use the normal Log in on the site."))
		if not has_role:
			u.append("roles", {"role": role})
			u.flags.ignore_permissions = True
			u.save(ignore_permissions=True)
		return u
	u = frappe.get_doc(dict(doctype="User", email=email, first_name=full_name or "Citizen", enabled=1, user_type="Website User",
	                        send_welcome_email=0, mobile_no=phone or None, roles=[{"role": role}]))
	u.flags.ignore_permissions = True
	u.insert(ignore_permissions=True)
	return u


def _login_as(user):
	lm = frappe.local.login_manager
	lm.user = user
	lm.post_login()


# ───────────────────────────── citizens: mobile or email, no code ─────────────────────────────
@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=600)
def soft_login(identifier, full_name=None):
	ident = (identifier or "").strip().lower()
	email = phone = ""
	if "@" in ident:
		if not validate_email_address(ident):
			frappe.throw(_("Enter a valid email address"))
		email = ident
	else:
		phone = _phone(ident)
		if not phone:
			frappe.throw(_("Enter a valid 10-digit mobile number, or an email"))
	if _volunteer(email, phone):
		frappe.throw(_("Volunteers log in with a code sent to their email. Please use Volunteer log in."))
	if not email:
		email = frappe.db.get_value("User", {"mobile_no": phone}, "name") or f"{phone}@{PHONE_DOMAIN}"
	u = _user_for(email.lower(), CITIZEN_ROLE, (full_name or "").strip()[:60], phone)
	if full_name and u.first_name == "Citizen":
		frappe.db.set_value("User", u.name, "first_name", full_name.strip()[:60])
	_login_as(u.name)
	return {"user": u.name, "name": frappe.db.get_value("User", u.name, "full_name")}


# ───────────────────────────── email codes (volunteer login, volunteer sign-up check) ─────────────────────────────
def _key(purpose, email):
	return f"hr_code:{purpose}:{email}"


def _hash(code, email):
	return hashlib.sha256(f"{code}:{email}:{frappe.local.site}".encode()).hexdigest()


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=600)
def send_code(email, purpose="login"):
	"""purpose: login (only for approved volunteers) | verify (any email, used when someone applies to volunteer)."""
	email = (email or "").strip().lower()
	if not validate_email_address(email):
		frappe.throw(_("Enter a valid email address"))
	if purpose not in ("login", "verify"):
		frappe.throw(_("Unknown purpose"))
	if purpose == "verify" or _volunteer(email):    # same answer either way, so nobody can probe who is a volunteer
		code = f"{secrets.randbelow(10 ** 6):06d}"
		frappe.cache().set_value(_key(purpose, email), {"h": _hash(code, email), "tries": 0}, expires_in_sec=CODE_MINUTES * 60)
		try:
			frappe.sendmail(recipients=[email], now=True, subject="Your Hasiru Ratha code",
			                message=f"<p>Your Hasiru Ratha code is <b style='font-size:20px;letter-spacing:3px'>{code}</b></p><p>It works for {CODE_MINUTES} minutes. If you did not ask for it, ignore this email.</p>")
		except Exception:
			frappe.log_error(title="Hasiru Ratha: could not send code")
			frappe.throw(_("We could not send the email right now. Please try again later."))
	return {"sent": True}


def _check_code(email, purpose, code):
	key = _key(purpose, email)
	data = frappe.cache().get_value(key)
	if not data:
		frappe.throw(_("That code has expired or was not asked for. Please ask for a new one."))
	if data["tries"] >= MAX_TRIES:
		frappe.cache().delete_value(key)
		frappe.throw(_("Too many wrong tries. Please ask for a new code."))
	if not hmac.compare_digest(data["h"], _hash((code or "").strip(), email)):
		data["tries"] += 1
		frappe.cache().set_value(key, data, expires_in_sec=CODE_MINUTES * 60)
		frappe.throw(_("That code is not right"))
	frappe.cache().delete_value(key)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=600)
def volunteer_login(email, code):
	email = (email or "").strip().lower()
	_check_code(email, "login", code)
	v = _volunteer(email)
	if not v:
		frappe.throw(_("This email is not an approved volunteer."))
	u = _user_for(email, VOLUNTEER_ROLE, v.volunteer_name or "", proven=True)
	_login_as(u.name)
	return {"user": u.name, "name": v.volunteer_name}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=600)
def verify_email(email, code):
	"""For the volunteer sign-up form: marks the email as confirmed for one hour."""
	email = (email or "").strip().lower()
	_check_code(email, "verify", code)
	frappe.cache().set_value(f"hr_verified:{email}", 1, expires_in_sec=3600)
	return {"verified": True}


def is_email_verified(email):
	"""Server-side check to use in the volunteer request's validate(): frappe.throw if this is False."""
	return bool(frappe.cache().get_value(f"hr_verified:{(email or '').strip().lower()}"))
