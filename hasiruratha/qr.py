# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""QR codes for Hasiru Ratha records: open, update the status, and verify completion.

One QR per record. The QR only holds a link (/qr-view?doctype=..&name=..), so it never changes when the
status changes: the page behind it always shows the live status and the actions this person may take.

  volunteer scans -> moves a task forward / says "work done" (with a photo)
  admin scans     -> changes any status, or answers "Yes, it's done" / "Not done yet"
  anyone else     -> read-only view (public record types only)
"""
import base64
import json
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import cint, getdate, now_datetime, today

# Records whose QR page may be opened by anyone (read only).
PUBLIC_DOCTYPES = {"HR Tree", "HR Visit", "HR Tree Report"}

# Records whose QR page requires a signed-in volunteer or admin.
MEMBER_DOCTYPES = {
	"HR Volunteer Task", "HR Volunteer", "HR Care Log",
	"HR Citizen Planting", "HR Site", "HR Request", "HR Citizen Report",
}

QR_DOCTYPES = PUBLIC_DOCTYPES | MEMBER_DOCTYPES

MAX_PHOTO = 3 * 1024 * 1024

# How each record type behaves when its QR is scanned.
#   title        field shown as the heading
#   photo        field holding the main photo (shown on the page)
#   status       status field (None: the record has no status)
#   admin_status statuses an admin may set (None: read the Select options)
#   volunteer    statuses the assigned volunteer may set directly
#   owner        how to tell the volunteer this record is theirs
#   work_done    True: the volunteer presses "I finished this" (needs a photo); an admin then verifies
#   done_status  status that means "volunteer says finished" when work_done is False (tasks)
#   verify_to    status an admin's "Yes, it's done" sets
#   reopen_to    status an admin's "Not done yet" sets
#   proof        field that keeps the volunteer's proof photo
#   note         field that keeps the volunteer's note
#   show         extra fields listed on the page
FLOW = {
	"HR Tree": {
		"title": "tree_id", "photo": "photo_url", "status": "status",
	},
	"HR Site": {
		"title": "site_name", "photo": "photo_url", "status": "status",
		"show": ["site_id", "type", "road", "area", "tree_count", "priority"],
	},
	"HR Citizen Planting": {
		"title": "road", "photo": "photo", "status": "status",
		"show": ["area", "road", "number_of_trees", "address", "site", "tree"],
	},
	"HR Request": {
		"title": "title", "photo": "photo", "status": "status",
		"show": ["request_type", "issue_type", "area", "road", "landmark", "nearest_site", "related_tree"],
	},
	"HR Citizen Report": {
		"title": "issue_type", "status": "status",
		"show": ["issue_type", "report", "assigned_volunteer", "resolved_on"],
	},
	"HR Volunteer": {
		"title": "volunteer_name",
		"show": ["volunteer_id", "area", "road", "availability", "active"],
	},
	"HR Care Log": {
		"title": "activity", "photo": "photo",
		"show": ["log_date", "activity", "tree", "site", "volunteer_name", "hours", "notes"],
	},
	"HR Volunteer Task": {
		"title": "title", "photo": "spot_photo", "status": "status",
		"show": ["task_type", "volunteer_name", "scheduled_date", "scheduled_time", "area", "road",
		         "tree_id", "report_id", "visit_id", "admin_note", "volunteer_note", "completed_on"],
		"volunteer": ["Accepted", "On the way", "Done", "Could not complete", "Declined"],
		"owner": ("volunteer_id", "volunteer"),
		"done_status": "Done", "verify_to": "Done", "reopen_to": "Assigned",
		"proof": "proof_photo", "note": "volunteer_note", "proof_needed": ["Done"],
	},
	"HR Tree Report": {
		"title": "report_id", "photo": "photo_url", "status": "status",
		"volunteer": ["Acknowledged", "In Progress", "On Hold"],
		"owner": ("assigned_volunteer_id", "volunteer"),
		"work_done": True, "verify_to": "Resolved", "reopen_to": "In Progress",
		"proof": "resolution_photo", "note": "resolution_notes",
	},
	"HR Visit": {
		"title": "visit_id", "photo": "photo_url", "status": "status",
		"admin_status": ["Planned", "Scheduled", "Completed"],
		"volunteer": [],
		"owner": ("visit", "volunteer"),  # matched through the volunteer's tasks / the team list
		"work_done": True, "verify_to": "Completed", "reopen_to": "Planned",
		"proof": "proof_photo", "note": "completion_note",
	},
}


# ───────────────────────────── URLs ─────────────────────────────
def qr_view_url(doctype, name):
	"""Stable, shareable URL for a record QR code."""
	return "{base}/qr-view?doctype={dt}&name={name}".format(
		base=frappe.utils.get_url().rstrip("/"), dt=quote(doctype or ""), name=quote(name or ""))


def qr_admin_url(doctype, name):
	"""Admin scan page (HR console side): status, verify, send back."""
	return "{base}/qr-admin?doctype={dt}&name={name}".format(
		base=frappe.utils.get_url().rstrip("/"), dt=quote(doctype or ""), name=quote(name or ""))


def qr_label_url(doctype, name):
	"""Printable QR label for one record."""
	return "{base}/record-qr?doctype={dt}&name={name}".format(
		base=frappe.utils.get_url().rstrip("/"), dt=quote(doctype or ""), name=quote(name or ""))


def is_public(doctype):
	return doctype in PUBLIC_DOCTYPES


def is_allowed(doctype):
	return doctype in QR_DOCTYPES


# ───────────────────────────── who is scanning ─────────────────────────────
def _api():
	from hasiruratha import api

	return api


def _volunteer_id(user=None):
	"""HR Volunteer name of the signed-in volunteer (matched by the linked user, then by email)."""
	user = user or frappe.session.user
	if user == "Guest":
		return None
	vid = frappe.db.get_value("HR Volunteer", {"user": user}, "name")
	if not vid and frappe.get_meta("HR Volunteer").has_field("email"):
		vid = frappe.db.get_value("HR Volunteer", {"email": user}, "name")
	return vid


def _is_mine(doctype, doc, user=None):
	"""Is this record assigned to the signed-in volunteer?"""
	vid = _volunteer_id(user)
	if not vid:
		return False
	vol = frappe.db.get_value("HR Volunteer", vid, ["volunteer_id", "active"], as_dict=True)
	if not vol or not cint(vol.active):
		return False
	ids = {vid, vol.volunteer_id}
	if doctype == "HR Volunteer Task":
		return doc.volunteer_id in ids
	if doctype == "HR Tree Report":
		return (doc.assigned_volunteer_id or "") in ids
	if doctype == "HR Visit":
		if frappe.db.exists("HR Volunteer Task", {"visit_id": doc.name, "volunteer_id": ["in", list(ids)]}):
			return True
		return bool(doc.team) and any(i and i in doc.team for i in ids)
	return False


def _admin_statuses(doctype):
	cfg = FLOW[doctype]
	if cfg.get("admin_status"):
		return list(cfg["admin_status"])
	df = frappe.get_meta(doctype).get_field(cfg["status"])
	return [o for o in (df.options or "").split("\n") if o] if df else []


def _awaiting(doctype, doc):
	"""Volunteer says it is finished and an admin has not answered yet."""
	cfg = FLOW[doctype]
	if cint(doc.get("verified")):
		return False
	if cfg.get("work_done"):
		return bool(cint(doc.get("work_done"))) and doc.get(cfg["status"]) != cfg["verify_to"]
	if cfg.get("done_status"):
		return doc.get(cfg["status"]) == cfg["done_status"]
	return False


def panel(doctype, name, console=False):
	"""Everything the QR page needs to show the status box for the person who scanned it.
	console=True only on the admin page (/qr-admin); the public /qr-view page never shows admin controls."""
	cfg = FLOW.get(doctype) or {}
	out = {"has_status": bool(cfg.get("status")), "mode": "view", "status": "", "choices": [], "awaiting": False,
	       "verified": False, "verified_by": "", "verified_on": "", "work_done_by": "", "work_done_on": "",
	       "needs_photo": False, "can_finish": False}
	if not cfg.get("status"):
		return out
	doc = frappe.get_doc(doctype, name)
	api = _api()
	out["status"] = doc.get(cfg["status"]) or ""
	out["verified"] = bool(cint(doc.get("verified")))
	out["verified_by"] = doc.get("verified_by") or ""
	out["verified_on"] = str(doc.get("verified_on") or "")[:16]
	out["work_done_by"] = doc.get("work_done_by") or ""
	out["work_done_on"] = str(doc.get("work_done_on") or "")[:16]
	out["awaiting"] = _awaiting(doctype, doc)

	user = frappe.session.user
	if user == "Guest" or not api._is_member(user):
		return out
	if api._is_admin(user):
		if not console:
			return out
		out["mode"] = "admin"
		out["choices"] = _admin_statuses(doctype)
		out["can_verify"] = bool(cfg.get("verify_to")) and out["awaiting"]
		out["needs_photo"] = False
		return out
	if cfg.get("owner") and _is_mine(doctype, doc, user):
		out["mode"] = "volunteer"
		out["choices"] = list(cfg.get("volunteer", []))
		out["needs_photo"] = bool(cfg.get("proof_needed"))
		out["can_finish"] = bool(cfg.get("work_done")) and not out["verified"] and not out["awaiting"]
		out["finish_needs_photo"] = True
	return out


# ───────────────────────────── helpers ─────────────────────────────
def _check(doctype, name):
	if doctype not in FLOW or not FLOW[doctype].get("status"):
		frappe.throw(_("This record has no status to change."))
	if not name or not frappe.db.exists(doctype, name):
		frappe.throw(_("Record not found."))
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please sign in"), frappe.AuthenticationError)
	api = _api()
	if not api._is_member(user):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return api._is_admin(user)


def _save_photo(doctype, name, field, photo, tag):
	"""Store a (resized) photo sent as a data-URL and return its file URL."""
	data = base64.b64decode(photo.split(",", 1)[1] if photo.startswith("data:") else photo)
	if len(data) > MAX_PHOTO:
		frappe.throw(_("Photo is too large (max 3 MB)"))
	f = frappe.get_doc(dict(
		doctype="File", file_name="{0}-{1}.jpg".format(name, tag), attached_to_doctype=doctype,
		attached_to_name=name, attached_to_field=field, content=data, is_private=0,
	)).insert(ignore_permissions=True)
	return f.file_url


def _tell_admins(doctype, name, text):
	try:
		from hasiruratha import citizen_api

		citizen_api._todo_admins(doctype, name, text)
	except Exception:
		frappe.log_error(title="Hasiru Ratha QR: could not notify admins")


def _tell_user(user, doctype, name, text):
	try:
		if user and frappe.db.exists("User", user):
			frappe.get_doc(dict(doctype="Notification Log", for_user=user, type="Alert",
			                    document_type=doctype, document_name=name, subject=text)).insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="Hasiru Ratha QR: could not notify")


def _volunteer_user(doctype, doc):
	vid = doc.get("volunteer_id") or doc.get("assigned_volunteer_id")
	return frappe.db.get_value("HR Volunteer", vid, "user") if vid else None


def _label(doctype, doc):
	return doc.get(FLOW[doctype]["title"]) or doc.name


# ───────────────────────────── actions (called from the QR page) ─────────────────────────────
@frappe.whitelist(methods=["POST"])
def set_status(doctype, name, status, note=None, photo=None):
	"""Scan -> change the status. Admin: any status. Volunteer: only the steps allowed on their own record."""
	is_admin = _check(doctype, name)
	cfg = FLOW[doctype]
	doc = frappe.get_doc(doctype, name)
	status = (status or "").strip()

	if is_admin:
		if status not in _admin_statuses(doctype):
			frappe.throw(_("Choose a valid status"))
	else:
		if not (cfg.get("owner") and _is_mine(doctype, doc)):
			frappe.throw(_("This is not assigned to you."), frappe.PermissionError)
		if cint(doc.get("verified")):
			frappe.throw(_("The admin has already verified this as done."))
		if status not in cfg.get("volunteer", []):
			frappe.throw(_("You cannot set this status."), frappe.PermissionError)
		if status in cfg.get("proof_needed", []) and not (photo or doc.get(cfg.get("proof") or "")):
			frappe.throw(_("Add a photo as proof first."))

	if photo and cfg.get("proof"):
		doc.set(cfg["proof"], _save_photo(doctype, name, cfg["proof"], photo, "proof"))
	if note and cfg.get("note") and not is_admin:
		doc.set(cfg["note"], note[:500])
	elif note and doctype == "HR Volunteer Task" and is_admin:
		doc.admin_note = note[:500]

	doc.set(cfg["status"], status)
	if doctype == "HR Volunteer Task" and status == "Done":
		doc.completed_on = now_datetime()
	if cfg.get("verify_to"):
		if is_admin and status == cfg["verify_to"]:
			# an admin who sets the finished status has verified it
			doc.verified, doc.verified_by, doc.verified_on = 1, frappe.session.user, now_datetime()
		else:
			doc.verified, doc.verified_by, doc.verified_on = 0, None, None
	if doctype == "HR Tree Report":
		doc.resolved_on = getdate(today()) if status == "Resolved" else None
	if doctype == "HR Visit" and status == "Completed":
		doc.actual_date = doc.actual_date or getdate(today())
	doc.save(ignore_permissions=True)

	if not is_admin:
		who = frappe.db.get_value("HR Volunteer", _volunteer_id(), "volunteer_name") or frappe.session.user
		line = _("{0}: {1} is now {2}").format(who, _label(doctype, doc), status)
		if _awaiting(doctype, doc):
			_tell_admins(doctype, name, line + _(" - scan the QR to verify"))
		elif doctype == "HR Volunteer Task":
			_tell_user(doc.assigned_by, doctype, name, line)
	return {"success": True, "status": status}


@frappe.whitelist(methods=["POST"])
def finish_work(doctype, name, note=None, photo=None):
	"""Volunteer scans their record and says 'I finished this' (photo required). The admin then verifies."""
	_check(doctype, name)
	cfg = FLOW[doctype]
	if not cfg.get("work_done"):
		frappe.throw(_("Use the status box for this record."))
	doc = frappe.get_doc(doctype, name)
	if not _is_mine(doctype, doc):
		frappe.throw(_("This is not assigned to you."), frappe.PermissionError)
	if cint(doc.verified):
		frappe.throw(_("The admin has already verified this as done."))
	if not (photo or doc.get(cfg["proof"])):
		frappe.throw(_("Add a photo as proof first."))
	if photo:
		doc.set(cfg["proof"], _save_photo(doctype, name, cfg["proof"], photo, "proof"))
	if note:
		doc.set(cfg["note"], note[:500])
	vol = frappe.db.get_value("HR Volunteer", _volunteer_id(), "volunteer_name") or frappe.session.user
	doc.work_done, doc.work_done_by, doc.work_done_on = 1, vol, now_datetime()
	if doctype == "HR Tree Report" and doc.status in ("Open", "Acknowledged", "Assigned", "On Hold"):
		doc.status = "In Progress"
	doc.save(ignore_permissions=True)
	_tell_admins(doctype, name, _("{0} says {1} is done - scan the QR to verify").format(vol, _label(doctype, doc)))
	return {"success": True}


@frappe.whitelist(methods=["POST"])
def verify(doctype, name, approve=1, note=None):
	"""Admin scans the QR and answers: yes it is done / not done yet."""
	is_admin = _check(doctype, name)
	if not is_admin:
		frappe.throw(_("Only an admin can verify."), frappe.PermissionError)
	cfg = FLOW[doctype]
	if not cfg.get("verify_to"):
		frappe.throw(_("Nothing to verify on this record."))
	doc = frappe.get_doc(doctype, name)
	if not _awaiting(doctype, doc):
		frappe.throw(_("The volunteer has not said this is done yet."))
	if cint(approve):
		doc.set(cfg["status"], cfg["verify_to"])
		doc.verified, doc.verified_by, doc.verified_on = 1, frappe.session.user, now_datetime()
		if doctype == "HR Tree Report":
			doc.resolved_on = getdate(today())
		if doctype == "HR Visit":
			doc.actual_date = doc.actual_date or getdate(today())
		msg = _("{0} was verified as done").format(_label(doctype, doc))
	else:
		doc.set(cfg["status"], cfg["reopen_to"])
		doc.verified, doc.verified_by, doc.verified_on = 0, None, None
		if cfg.get("work_done"):
			doc.work_done = 0
		if doctype == "HR Tree Report":
			doc.resolved_on = None
		if note:
			if doctype == "HR Volunteer Task":
				doc.admin_note = note[:500]
			elif doctype == "HR Visit":
				doc.notes = ((doc.notes or "") + "\n" + _("Admin: ") + note)[:1000]
		msg = _("{0} was sent back: not done yet").format(_label(doctype, doc))
	doc.save(ignore_permissions=True)
	_tell_user(_volunteer_user(doctype, doc), doctype, name, msg + (": " + note if note and not cint(approve) else ""))
	return {"success": True, "status": doc.get(cfg["status"]), "verified": cint(doc.get("verified"))}


# ───────────────────────────── reading the link ─────────────────────────────
def _param(key):
	"""A query-string value, from form_dict or (as a fallback) the raw request."""
	v = frappe.form_dict.get(key)
	if not v and getattr(frappe, "request", None) is not None:
		try:
			v = frappe.request.args.get(key)
		except Exception:
			v = None
	return (v or "").strip()


def resolve_record():
	"""(doctype, name, reason) from the page link. doctype/name are None when the link cannot be used;
	reason says why, so the page can tell the person instead of a bare 'not available'."""
	raw = _param("doctype")
	name = _param("name")
	doctype = next((d for d in QR_DOCTYPES if d.lower() == raw.lower().replace("_", " ")), None) if raw else None
	if not raw:
		return None, name, "The link has no record type."
	if not doctype:
		return None, name, "'%s' has no QR page." % raw
	if not name:
		return doctype, None, "The link has no record name."
	if frappe.db.exists(doctype, name):
		return doctype, name, ""
	# the printed name may be the tree / visit / report ID rather than the internal name
	title = FLOW.get(doctype, {}).get("title")
	if title and frappe.get_meta(doctype).has_field(title):
		hit = frappe.db.get_value(doctype, {title: name}, "name")
		if hit:
			return doctype, hit, ""
	return doctype, name, "No %s named '%s' was found." % (doctype, name)
