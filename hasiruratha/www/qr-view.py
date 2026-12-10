# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""QR landing page for Hasiru Ratha records.

Who sees what:
  citizen    only the tree / planting / report / request they made: ID, photo, status, a few details
  volunteer  records of the work (tasks, visits, care logs) and can update the ones assigned to them
  admin      goes on to /qr-admin (status, verify)
  visitor    a short summary of a tree (what the public map already shows), nothing else

Visits, tasks, care logs, volunteers and spots are never shown to a citizen.
"""
import frappe
from hasiruratha import api, qr, web_context
from hasiruratha.qr import (CITIZEN_STATUS_MSG, CITIZEN_VIEW, FLOW, MEMBER_DOCTYPES, PUBLIC_DOCTYPES,
                            QR_DOCTYPES, qr_label_url, qr_view_url)

no_cache = 1


def _get(doctype, name, fields):
	return frappe.db.get_value(doctype, name, fields, as_dict=True)


def _site(site_id):
	if not site_id:
		return {}
	return frappe.db.get_value(
		"HR Site", site_id,
		["name", "site_name", "road", "area", "gps_lat", "gps_lng", "photo_url"],
		as_dict=True,
	) or {}


# where "back" goes for a citizen, and what the page is called
CITIZEN_BACK = {
	"HR Tree": ("/my-trees", "My trees"), "HR Citizen Planting": ("/my-trees", "My trees"),
	"HR Tree Report": ("/my-reports", "My reports"), "HR Citizen Report": ("/my-reports", "My reports"),
	"HR Request": ("/my-requests", "My requests"),
}
CITIZEN_HEADING = {
	"HR Tree": "Tree %s", "HR Tree Report": "Report %s", "HR Citizen Planting": "Planting request %s",
	"HR Citizen Report": "Report %s", "HR Request": "%s",
}


def _steps(doctype, status_field, status):
	"""(steps, index) from the status options, so a citizen sees how far the record has come. None for a tree."""
	if doctype == "HR Tree":
		return None
	df = frappe.get_meta(doctype).get_field(status_field)
	opts = [o.strip() for o in ((df.options or "") if df else "").split("\n") if o.strip()]
	steps = [o for o in opts if not any(n in o.lower() for n in ("reject", "cancel", "duplicate", "declin", "invalid", "withdraw"))]
	if len(steps) < 2 or status not in steps:
		return None
	return {"steps": steps, "index": steps.index(status)}


def _citizen_context(context, doctype, doc, who):
	"""What a citizen (or a visitor, for a tree) is allowed to see. Nothing else is read from the record."""
	cfg = CITIZEN_VIEW[doctype]
	meta = frappe.get_meta(doctype)
	public = who == "public"
	ident = doc.get(cfg["title"]) or doc.name
	context.found = True
	context.citizen_view = True
	context.title = context.heading = CITIZEN_HEADING[doctype] % ident
	rows, site = [], {}
	if doctype == "HR Tree":
		site = _site(doc.site_id)
	for field, label in cfg["fields"]:
		if public and field not in ("species", "status"):
			continue
		val = doc.get(field)
		df = meta.get_field(field)
		if df and df.fieldtype == "Check":
			val = "Yes" if val else "No"
		if val not in (None, "", 0):
			rows.append([label, str(val)])
	if doctype == "HR Tree":
		if site.get("area"):
			rows.append(["Area", site.area])
		if site.get("road"):
			rows.append(["Road", site.road])
	context.details = rows
	context.photo = doc.get(cfg["photo"]) or (site.get("photo_url") if site else "") or ""
	status = doc.get("status") or ""
	context.citizen_msg = CITIZEN_STATUS_MSG.get(status, "")
	context.progress = None if public else _steps(doctype, "status", status)
	if not public:
		context.notes = (doc.get(cfg["notes"]) if cfg.get("notes") else "") or ""
		context.resolution_notes = (doc.get(cfg["resolution"]) if cfg.get("resolution") else "") or ""
		context.second_photo = (doc.get(cfg["photo2"]) if cfg.get("photo2") else "") or ""
		if doctype == "HR Tree" and doc.gps_lat and doc.gps_lng:
			context.map_url = "https://www.google.com/maps?q=%s,%s" % (doc.gps_lat, doc.gps_lng)
		linked_tree = doc.get("tree") or (doc.get("tree_id") if doctype == "HR Tree Report" else None)
		if linked_tree and frappe.db.exists("HR Tree", linked_tree) and qr.is_owner("HR Tree", frappe.get_doc("HR Tree", linked_tree)):
			context.tree_url = qr_view_url("HR Tree", linked_tree)
		back = CITIZEN_BACK.get(doctype)
		if back:
			context.back_url, context.back_label = back
		context.label_url = qr_label_url(doctype, doc.name)
	return context


def get_context(context):
	doctype, name, reason = qr.resolve_record()
	context.rec_doctype = doctype or ""
	context.record_name = name or ""
	context.found = False
	context.reason = reason
	context.public_page = doctype in PUBLIC_DOCTYPES

	if reason:
		return context

	path = "/qr-view?doctype=%s&name=%s" % (frappe.utils.quote(doctype), frappe.utils.quote(name))
	doc = frappe.get_doc(doctype, name)
	who = qr.viewer(doctype, doc)
	context.citizen_view = False
	if who == "none":
		if doctype in MEMBER_DOCTYPES:
			# visits, tasks, care logs, volunteers, spots: volunteers and admins only
			go = web_context.need_member_url(path)
		elif frappe.session.user == "Guest":
			go = "/citizen-login?redirect-to=" + frappe.utils.quote(path, safe="")
		else:
			go = None
		if go:
			frappe.local.flags.redirect_location = go
			raise frappe.Redirect
		context.reason = "This QR code belongs to someone else's record, so only that person and the Hasiru Ratha team can open it."
		return context

	web_context.base(context, "qr-view", "Hasiru Ratha QR")
	context.qr_url = qr_view_url(doctype, name)
	context.record_url = context.qr_url
	context.is_admin = api._is_admin(frappe.session.user)
	# admin scanning lives on /qr-admin (HR console side); this page is the citizen / volunteer view
	if context.is_admin and not context.get("console_mode"):
		frappe.local.flags.redirect_location = "/qr-admin?doctype=%s&name=%s" % (
			frappe.utils.quote(doctype), frappe.utils.quote(name))
		raise frappe.Redirect

	if who in ("owner", "public"):
		_citizen_context(context, doctype, doc, who)
	elif doctype == "HR Tree":
		row = _get(doctype, name, [
			"tree_id", "site_id", "species", "planting_type", "condition", "status",
			"date_planted", "last_watered", "last_maintenance", "photo_url",
			"gps_lat", "gps_lng", "notes",
		])
		if row:
			site = _site(row.site_id)
			context.found = True
			context.title = "Tree %s" % (row.tree_id or name)
			context.heading = "Tree %s" % (row.tree_id or name)
			context.details = [
				["Species", row.species or "Not known yet"],
				["Planting type", row.planting_type or ""],
				["Condition", row.condition or ""],
				["Status", row.status or ""],
				["Date planted", str(row.date_planted or "")],
				["Last watered", str(row.last_watered or "")],
				["Last maintenance", str(row.last_maintenance or "")],
				["Site", site.get("site_name") or site.get("name") or ""],
				["Road", site.get("road") or ""],
				["Area", site.get("area") or ""],
			]
			context.photo = row.photo_url or site.get("photo_url") or ""
			if row.gps_lat and row.gps_lng:
				context.map_url = "https://www.google.com/maps?q=%s,%s" % (row.gps_lat, row.gps_lng)
			context.notes = row.notes or ""

	elif doctype == "HR Visit":
		row = _get(doctype, name, [
			"visit_id", "site_id", "tree_id", "status", "planned_date", "planned_time",
			"actual_date", "service_type", "condition", "notes", "photo_url", "team", "proof_photo",
			"completion_note",
		])
		if row:
			site = _site(row.site_id)
			context.found = True
			context.title = "Visit %s" % (row.visit_id or name)
			context.heading = "Visit %s" % (row.visit_id or name)
			context.details = [
				["Status", row.status or ""],
				["Service", row.service_type or ""],
				["Tree condition", row.condition or ""],
				["Planned date", str(row.planned_date or "")],
				["Planned time", row.planned_time or ""],
				["Actual date", str(row.actual_date or "")],
				["Site", site.get("site_name") or site.get("name") or ""],
				["Road", site.get("road") or ""],
				["Area", site.get("area") or ""],
				["Team", row.team or ""],
			]
			context.photo = row.photo_url or ""
			context.second_photo = row.proof_photo or ""
			context.notes = row.notes or ""
			context.resolution_notes = row.completion_note or ""
			if row.tree_id:
				context.tree_url = "/qr-view?doctype=HR%20Tree&name=%s" % frappe.utils.quote(row.tree_id)

	elif doctype == "HR Tree Report":
		row = _get(doctype, name, [
			"report_id", "tree_id", "site_id", "reported_on", "issue_type", "description",
			"priority", "status", "photo_url", "resolution_photo", "resolution_notes",
			"resolved_on", "gps_lat", "gps_lng",
		])
		if row:
			site = _site(row.site_id)
			context.found = True
			context.title = "Tree report %s" % (row.report_id or name)
			context.heading = "Tree report %s" % (row.report_id or name)
			context.details = [
				["Issue", row.issue_type or ""],
				["Priority", row.priority or ""],
				["Status", row.status or ""],
				["Reported on", str(row.reported_on or "")],
				["Resolved on", str(row.resolved_on or "")],
				["Site", site.get("site_name") or site.get("name") or ""],
				["Road", site.get("road") or ""],
				["Area", site.get("area") or ""],
			]
			context.photo = row.photo_url or ""
			context.second_photo = row.resolution_photo or ""
			context.notes = row.description or ""
			context.resolution_notes = row.resolution_notes or ""
			if row.tree_id:
				context.tree_url = "/qr-view?doctype=HR%20Tree&name=%s" % frappe.utils.quote(row.tree_id)
			if row.gps_lat and row.gps_lng:
				context.map_url = "https://www.google.com/maps?q=%s,%s" % (row.gps_lat, row.gps_lng)

	else:
		# Restricted records. Admins see the useful fields; other signed-in members only a short summary,
		# except a volunteer's own task and the spots (road / area are not personal).
		cfg = FLOW[doctype]
		fields = [cfg["title"]] + list(cfg.get("show", [])) + ([cfg["photo"]] if cfg.get("photo") else [])
		row = frappe.get_doc(doctype, name)
		own_task = doctype == "HR Volunteer Task" and qr._is_mine(doctype, row)
		full = context.is_admin or own_task or doctype == "HR Site"
		context.found = True
		context.title = "%s %s" % (doctype.replace("HR ", ""), name)
		context.heading = row.get(cfg["title"]) or name
		if full:
			meta = frappe.get_meta(doctype)
			rows = [["Record ID", name]]
			for f in cfg.get("show", []):
				df = meta.get_field(f)
				val = row.get(f)
				if df and df.fieldtype == "Check":
					val = "Yes" if val else "No"
				rows.append([(df.label if df else f), str(val) if val not in (None, "") else ""])
			context.details = rows
			if cfg.get("photo"):
				context.photo = row.get(cfg["photo"]) or ""
			if doctype == "HR Volunteer Task":
				context.second_photo = row.proof_photo or ""
				context.notes = row.admin_note or ""
				context.resolution_notes = row.volunteer_note or ""
				if row.tree_id:
					context.tree_url = "/qr-view?doctype=HR%20Tree&name=%s" % frappe.utils.quote(row.tree_id)
		else:
			context.details = [["Record ID", name]]
			context.restricted = True

	if context.found:
		context.status_panel = qr.panel(doctype, name, console=bool(context.get("console_mode")))
		context.panel_data = {"doctype": doctype, "name": name}
		context.is_guest = frappe.session.user == "Guest"
		context.sign_in_url = "/volunteer-login?redirect-to=" + frappe.utils.quote("/qr-view?doctype=%s&name=%s" % (doctype, name))

	return context
