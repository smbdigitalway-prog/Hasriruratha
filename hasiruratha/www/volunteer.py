# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""My volunteer record, on the website (not the Desk): the trees I look after, the trees I asked for, the tasks the admin gave me."""
import frappe
from frappe.utils import flt, formatdate, today

from hasiruratha import api, web_context

no_cache = 1
FINISHED = ("Done", "Could not complete", "Declined")
OVER = ("completed", "cancelled", "done", "closed")


def _d(value):
	return formatdate(value, "d MMM yyyy") if value else ""


def get_context(context):
	web_context.base(context, "volunteer", "My volunteer record")
	web_context.require_member("/volunteer")       # visitors go to volunteer sign-in, citizens get an explanation
	user = frappe.session.user
	context.is_admin = api._is_admin(user)
	vol = frappe.db.get_value("HR Volunteer", {"user": user}, ["name", "volunteer_name", "area", "primary_zone_id", "joined_date",
	                                                         "availability", "interests", "active"], as_dict=True)
	context.vol = vol
	if not vol:
		return
	vid = vol.name
	context.zone = frappe.db.get_value("HR Zone", vol.primary_zone_id, "zone_name") if vol.primary_zone_id else ""
	context.joined = _d(vol.joined_date)

	# 1. the trees I look after
	trees = frappe.db.sql("""
		select t.name, t.species, t.`condition` as cond, t.last_watered, s.area, s.road
		from `tabHR Tree` t left join `tabHR Site` s on s.name = t.site_id
		where t.owner_volunteer_id = %s and ifnull(t.status, '') != 'Merged' order by t.modified desc limit 40""", vid, as_dict=True)
	for t in trees:
		t.watered = _d(t.last_watered)
		t.where = ", ".join(x for x in (t.road, t.area) if x)
	context.trees = trees
	context.care_n = frappe.db.count("HR Care Log", {"volunteer": vid})
	context.hours = round(flt(frappe.db.sql("select sum(hours) from `tabHR Care Log` where volunteer = %s", vid)[0][0]), 1)

	# 2. the trees and visits I asked for
	reqs = frappe.get_all("HR Application", {"volunteer": vid, "application_type": ["!=", "Admin Assignment"]},
	                      ["name", "application_type", "tree", "visit", "status", "application_date", "reason"], order_by="creation desc", limit_page_length=15)
	for r in reqs:
		r.what = ("Visit " + r.visit) if r.application_type == "Visit Request" else (("Tree " + r.tree) if r.tree else "Join Hasiru Ratha")
		r.day = _d(r.application_date)
	context.reqs = reqs

	# my plantings and my reports (a volunteer can plant and report like anyone else)
	planted = frappe.get_all("HR Tree", {"owner": user}, ["name", "species", "status", "condition", "date_planted", "site_id"],
	                         order_by="creation desc", limit_page_length=20)
	for t in planted:
		a = frappe.db.get_value("HR Site", t.site_id, ["area", "road"], as_dict=True) or {}
		t.where = ", ".join(x for x in (a.get("road"), a.get("area")) if x)
		t.day = _d(t.date_planted)
	context.planted = planted
	reported = frappe.get_all("HR Tree Report", {"owner": user}, ["report_id", "tree_id", "issue_type", "status", "reported_on", "assigned_volunteer_name"],
	                          order_by="creation desc", limit_page_length=20)
	for r in reported:
		r.day = _d(r.reported_on)
	context.reported = reported

	# 3. the tasks the admin gave me (open first, then the latest finished ones)
	tasks = frappe.get_all("HR Volunteer Task", {"volunteer_id": vid},
	                       ["name", "title", "task_type", "status", "scheduled_date", "scheduled_time", "area", "road"],
	                       order_by="creation desc", limit_page_length=30)
	for t in tasks:
		t.when = " ".join(x for x in (_d(t.scheduled_date), t.scheduled_time or "") if x)
		t.where = ", ".join(x for x in (t.road, t.area) if x)
		t.open = t.status not in FINISHED
	context.tasks = sorted(tasks, key=lambda t: not t.open)[:15]
	context.tasks_open = sum(1 for t in tasks if t.open)

	# upcoming visits that still need people
	asked = set(frappe.get_all("HR Application", {"volunteer": vid, "application_type": "Visit Request", "status": ["in", ["Pending", "Approved"]]}, pluck="visit"))
	visits = frappe.get_all("HR Visit", filters={"planned_date": [">=", today()], "volunteers_needed": [">", 0]},
	                        fields=["visit_id", "area", "service_type", "planned_date", "planned_time", "volunteers_needed", "status"],
	                        order_by="planned_date asc", limit_page_length=12)
	context.visits = []
	for v in visits:
		if str(v.status or "").lower() in OVER:
			continue
		v.when = " ".join(x for x in (_d(v.planned_date), v.planned_time or "") if x)
		v.asked = v.visit_id in asked
		context.visits.append(v)
	context.visits = context.visits[:6]
