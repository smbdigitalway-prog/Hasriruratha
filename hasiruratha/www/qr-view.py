# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Public / restricted QR landing pages for Hasiru Ratha records.

Tree, visit and tree-report QR codes are public. Task, volunteer, care-log and
planting QR codes require a signed-in volunteer or admin.
"""
import frappe
from hasiruratha import api, qr, web_context
from hasiruratha.qr import FLOW, PUBLIC_DOCTYPES, QR_DOCTYPES, qr_view_url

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


def get_context(context):
	doctype, name, reason = qr.resolve_record()
	context.rec_doctype = doctype or ""
	context.record_name = name or ""
	context.found = False
	context.reason = reason
	context.public_page = doctype in PUBLIC_DOCTYPES

	if reason:
		return context

	if doctype not in PUBLIC_DOCTYPES:
		go = web_context.need_member_url("/qr-view?doctype=%s&name=%s" % (doctype, name))
		if go:
			frappe.local.flags.redirect_location = go
			raise frappe.Redirect

	web_context.base(context, "qr-view", "Hasiru Ratha QR")
	context.qr_url = qr_view_url(doctype, name)
	context.record_url = context.qr_url
	context.is_admin = api._is_admin(frappe.session.user)
	# admin scanning lives on /qr-admin (HR console side); this page is the citizen / volunteer view
	if context.is_admin and not context.get("console_mode"):
		frappe.local.flags.redirect_location = "/qr-admin?doctype=%s&name=%s" % (
			frappe.utils.quote(doctype), frappe.utils.quote(name))
		raise frappe.Redirect

	if doctype == "HR Tree":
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
