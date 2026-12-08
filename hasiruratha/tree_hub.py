# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""The tree directory behind /volunteer and /all-trees: how many trees there are, where, who looks after them,
and what the volunteers are doing. Volunteers see first names of caretakers; citizens only see whether a tree has one."""
import frappe
from frappe import _
from frappe.utils import cint, formatdate

from hasiruratha import care_api


def _viewer():
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	vol = frappe.db.get_value("HR Volunteer", {"user": user, "active": 1}, ["name", "primary_zone_id"], as_dict=True)
	return user, vol


@frappe.whitelist()
def summary():
	user, vol = _viewer()
	row = frappe.db.sql("""select count(*) as total, sum(ifnull(owner_volunteer_id, '') != '') as with_caretaker
		from `tabHR Tree` where ifnull(status, '') != 'Merged'""", as_dict=True)[0]
	total, cared = cint(row.total), cint(row.with_caretaker)
	zones = frappe.db.sql("""
		select s.zone_id as id, ifnull(z.zone_name, s.zone_id) as name, count(t.name) as trees,
		       sum(ifnull(t.owner_volunteer_id, '') = '') as without_caretaker
		from `tabHR Tree` t join `tabHR Site` s on s.name = t.site_id left join `tabHR Zone` z on z.name = s.zone_id
		where ifnull(t.status, '') != 'Merged' and ifnull(s.zone_id, '') != ''
		group by s.zone_id, z.zone_name order by trees desc""", as_dict=True)
	return {"total": total, "with_caretaker": cared, "without_caretaker": total - cared,
	        "volunteers": frappe.db.count("HR Volunteer", {"active": 1}), "zones": zones, "is_volunteer": bool(vol),
	        "mine": frappe.db.count("HR Tree", {"owner_volunteer_id": vol.name}) if vol else 0}


@frappe.whitelist()
def trees(zone=None, q=None, needs_caretaker=0, mine=0, start=0):
	user, vol = _viewer()
	cond, args = ["ifnull(t.status, '') != 'Merged'"], []
	if zone:
		cond.append("s.zone_id = %s")
		args.append(zone)
	if cint(needs_caretaker):
		cond.append("ifnull(t.owner_volunteer_id, '') = ''")
	if cint(mine) and vol:
		cond.append("t.owner_volunteer_id = %s")
		args.append(vol.name)
	q = (q or "").strip()[:60]
	if q:
		cond.append("(t.name like %s or ifnull(t.species, '') like %s or ifnull(s.area, '') like %s or ifnull(s.road, '') like %s)")
		args += ["%" + q + "%"] * 4
	rows = frappe.db.sql(f"""
		select t.name as tree, t.species, t.`condition` as cond, t.last_watered, (ifnull(t.owner_volunteer_id, '') = '') as free,
		       (t.owner_volunteer_id = %s) as mine, ifnull(v.volunteer_name, '') as caretaker,
		       s.area, s.road, ifnull(z.zone_name, s.zone_id) as zone
		from `tabHR Tree` t join `tabHR Site` s on s.name = t.site_id left join `tabHR Zone` z on z.name = s.zone_id
		left join `tabHR Volunteer` v on v.name = t.owner_volunteer_id
		where {' and '.join(cond)}
		order by free desc, t.last_watered asc, t.name limit 31 offset %s""", [vol.name if vol else ""] + args + [cint(start)], as_dict=True)
	asked = set()
	if vol:
		asked = set(frappe.get_all("HR Application", {"volunteer": vol.name, "status": "Pending", "tree": ["in", [r.tree for r in rows] or [""]]}, pluck="tree"))
	for r in rows:
		r.asked = r.tree in asked
		r.last_watered = formatdate(r.last_watered, "d MMM yyyy") if r.last_watered else ""
		if not vol:
			r.caretaker = ""          # citizens only see whether a tree has a caretaker
	return {"trees": rows[:30], "more": len(rows) > 30, "is_volunteer": bool(vol)}


@frappe.whitelist()
def activity():
	"""Who is doing what: the latest care by volunteers (first names only). Volunteers only."""
	user, vol = _viewer()
	if not vol:
		return []
	rows = frappe.db.sql("""
		select substring_index(ifnull(v.volunteer_name, 'A volunteer'), ' ', 1) as who, c.activity, c.tree, c.log_date
		from `tabHR Care Log` c left join `tabHR Volunteer` v on v.name = c.volunteer
		order by c.log_date desc, c.creation desc limit 12""", as_dict=True)
	for r in rows:
		r.day = formatdate(r.log_date, "d MMM") if r.log_date else ""
	return rows


def _img(url):
	url = (url or "").strip()
	return url if url.startswith(("/files/", "/private/files/", "https://")) else ""


@frappe.whitelist()
def detail(tree=None):
	"""Everything about one tree: photo, place, GPS, status, who looks after it, open problems and recent care."""
	user, vol = _viewer()
	t = frappe.db.get_value("HR Tree", tree, ["name", "species", "planting_type", "condition", "status", "tree_guard", "support_pole",
	                                          "owner_volunteer_id", "date_planted", "last_watered", "last_maintenance", "gps_lat", "gps_lng",
	                                          "photo_url", "site_id"], as_dict=True)
	if not t or t.status == "Merged":
		frappe.throw(_("Tree not found"))
	site = frappe.db.get_value("HR Site", t.site_id, ["site_name", "site_type", "road", "area", "zone_id", "gps_lat", "gps_lng", "photo_url"], as_dict=True) or {}
	zone = frappe.db.get_value("HR Zone", site.get("zone_id"), "zone_name") if site.get("zone_id") else ""
	lat, lng = t.gps_lat or site.get("gps_lat"), t.gps_lng or site.get("gps_lng")
	caretaker = frappe.db.get_value("HR Volunteer", t.owner_volunteer_id, "volunteer_name") if t.owner_volunteer_id else ""
	reports = frappe.get_all("HR Tree Report", {"tree_id": t.name, "status": ["not in", ["Resolved", "Closed", "Rejected"]]},
	                         ["report_id", "issue_type", "status", "priority", "description", "reported_on", "assigned_volunteer_name"],
	                         order_by="reported_on desc", limit_page_length=5)
	for r in reports:
		r.day = formatdate(r.reported_on, "d MMM yyyy") if r.reported_on else ""
		r.description = (r.description or "")[:140]
	care = []
	if vol:
		care = frappe.db.sql("""select substring_index(ifnull(v.volunteer_name, 'A volunteer'), ' ', 1) as who, c.activity, c.log_date
			from `tabHR Care Log` c left join `tabHR Volunteer` v on v.name = c.volunteer where c.tree = %s
			order by c.log_date desc, c.creation desc limit 5""", t.name, as_dict=True)
		for c in care:
			c.day = formatdate(c.log_date, "d MMM yyyy") if c.log_date else ""
	mine = bool(vol and t.owner_volunteer_id == vol.name)
	return {"tree": t.name, "photo": _img(t.photo_url) or _img(site.get("photo_url")), "species": t.species, "planting_type": t.planting_type,
	        "status": t.status, "condition": t.condition, "guard": t.tree_guard, "pole": t.support_pole,
	        "planted": formatdate(t.date_planted, "d MMM yyyy") if t.date_planted else "",
	        "watered": formatdate(t.last_watered, "d MMM yyyy") if t.last_watered else "",
	        "maintained": formatdate(t.last_maintenance, "d MMM yyyy") if t.last_maintenance else "",
	        "place": ", ".join(x for x in (site.get("road"), site.get("area"), zone) if x), "site_type": site.get("site_type") or "",
	        "lat": lat, "lng": lng, "has_caretaker": bool(t.owner_volunteer_id),
	        "caretaker": caretaker if vol else "", "mine": mine, "is_volunteer": bool(vol),
	        "asked": bool(vol and frappe.db.exists("HR Application", {"volunteer": vol.name, "tree": t.name, "status": "Pending"})),
	        "reports": reports, "care": care, "activities": list(care_api.ACTIVITIES) if mine else []}
