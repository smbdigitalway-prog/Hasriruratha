# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""What a signed-in volunteer can do on /volunteer: see the trees in every zone, offer to look after one,
and offer to join an upcoming visit. Each offer becomes a Pending HR Application that an admin accepts in one click."""
import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, getdate, today

from hasiruratha import citizen_api


def _volunteer():
	vol = frappe.db.get_value("HR Volunteer", {"user": frappe.session.user}, ["name", "volunteer_name", "active", "primary_zone_id"], as_dict=True)
	if not vol:
		frappe.throw(_("Only registered volunteers can do this."), frappe.PermissionError)
	if not cint(vol.active):
		frappe.throw(_("Your volunteer registration is not approved yet."))
	return vol


@frappe.whitelist()
def zones():
	"""Every zone with the number of trees in it, so a volunteer can see where trees are."""
	_volunteer()
	return frappe.db.sql("""
		select s.zone_id as id, ifnull(z.zone_name, s.zone_id) as name, count(t.name) as trees,
		       sum(ifnull(t.owner_volunteer_id, '') = '') as without_caretaker
		from `tabHR Tree` t join `tabHR Site` s on s.name = t.site_id left join `tabHR Zone` z on z.name = s.zone_id
		where ifnull(t.status, '') != 'Merged' and ifnull(s.zone_id, '') != ''
		group by s.zone_id, z.zone_name order by trees desc""", as_dict=True)


@frappe.whitelist()
def trees(zone=None, q=None, needs_caretaker=0, start=0):
	"""Trees to choose from. Shows place and care details only: never who the caretaker is."""
	vol = _volunteer()
	cond, args = ["ifnull(t.status, '') != 'Merged'"], []
	if zone:
		cond.append("s.zone_id = %s")
		args.append(zone)
	if cint(needs_caretaker):
		cond.append("ifnull(t.owner_volunteer_id, '') = ''")
	q = (q or "").strip()[:60]
	if q:
		cond.append("(t.name like %s or ifnull(t.species, '') like %s or ifnull(s.area, '') like %s or ifnull(s.road, '') like %s)")
		args += ["%" + q + "%"] * 4
	rows = frappe.db.sql(f"""
		select t.name as tree, t.species, t.status, t.`condition` as cond, t.last_watered, (ifnull(t.owner_volunteer_id, '') = '') as free,
		       (t.owner_volunteer_id = %s) as mine, s.area, s.road, ifnull(z.zone_name, s.zone_id) as zone
		from `tabHR Tree` t join `tabHR Site` s on s.name = t.site_id left join `tabHR Zone` z on z.name = s.zone_id
		where {' and '.join(cond)}
		order by free desc, t.last_watered asc, t.name limit 31 offset %s""", [vol.name] + args + [cint(start)], as_dict=True)
	asked = set(frappe.get_all("HR Application", {"volunteer": vol.name, "status": "Pending", "tree": ["in", [r.tree for r in rows] or [""]]}, pluck="tree"))
	for r in rows:
		r.asked = r.tree in asked
		r.last_watered = str(r.last_watered) if r.last_watered else ""
	return {"trees": rows[:30], "more": len(rows) > 30}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=40, seconds=3600)
def request_tree(tree=None, free=None):
	"""'I can look after this tree': a Pending request for the admin."""
	vol = _volunteer()
	t = frappe.db.get_value("HR Tree", tree, ["name", "owner_volunteer_id", "status"], as_dict=True)
	if not t or t.status == "Merged":
		frappe.throw(_("Tree not found"))
	if t.owner_volunteer_id == vol.name:
		return {"success": True, "already": True}
	if frappe.db.exists("HR Application", {"volunteer": vol.name, "tree": tree, "status": "Pending"}):
		return {"success": True, "already": True}
	when = (free or "").strip()[:120]
	app = frappe.get_doc({"doctype": "HR Application", "application_type": "Volunteer Application", "volunteer": vol.name, "tree": tree,
	                      "application_date": getdate(today()), "status": "Pending", "email_verified": 1,
	                      "reason": _("Would like to look after this tree.") + (_(" Free: {0}").format(when) if when else "")}).insert(ignore_permissions=True)
	citizen_api._todo_admins("HR Application", app.name, _("{0} would like to look after tree {1}.").format(vol.volunteer_name, tree))
	return {"success": True}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=40, seconds=3600)
def request_visit(visit=None, note=None):
	"""'I am available for this visit': a Pending request for the admin."""
	vol = _volunteer()
	v = frappe.db.get_value("HR Visit", visit, ["name", "planned_date"], as_dict=True)
	if not v:
		frappe.throw(_("Visit not found"))
	if frappe.db.exists("HR Application", {"volunteer": vol.name, "visit": visit, "status": ["in", ["Pending", "Approved"]]}):
		return {"success": True, "already": True}
	app = frappe.get_doc({"doctype": "HR Application", "application_type": "Visit Request", "volunteer": vol.name, "visit": visit,
	                      "application_date": getdate(today()), "status": "Pending", "email_verified": 1,
	                      "reason": (note or _("Available for this visit"))[:300]}).insert(ignore_permissions=True)
	citizen_api._todo_admins("HR Application", app.name, _("{0} is available for visit {1}.").format(vol.volunteer_name, visit))
	return {"success": True}
