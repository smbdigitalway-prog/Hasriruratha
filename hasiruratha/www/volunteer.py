# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""The volunteer's home on the website (not the Desk): my record, my upcoming tasks, my trees, my care log, upcoming visits."""
import frappe
from frappe.utils import flt, formatdate, today

from hasiruratha import api, web_context

no_cache = 1
FINISHED = ("Done", "Could not complete", "Declined")
OVER = ("completed", "cancelled", "done", "closed")


def _d(value):
	return formatdate(value, "d MMM yyyy") if value else ""


def get_context(context):
	web_context.base(context, "volunteer", "My volunteering")
	web_context.require_member("/volunteer")       # visitors go to volunteer sign-in, citizens get an explanation
	user = frappe.session.user
	context.is_admin = api._is_admin(user)
	vol = frappe.db.get_value("HR Volunteer", {"user": user}, ["name", "volunteer_name", "area", "primary_zone_id", "joined_date",
	                                                         "availability", "interests", "active"], as_dict=True)
	context.vol = vol
	if not vol:
		return
	vid = vol.name
	zone = frappe.db.get_value("HR Zone", vol.primary_zone_id, "zone_name") if vol.primary_zone_id else ""
	context.zone, context.joined = zone, _d(vol.joined_date)

	tasks = frappe.get_all("HR Volunteer Task", filters={"volunteer_id": vid, "status": ["not in", list(FINISHED)]},
	                       fields=["name", "title", "task_type", "status", "scheduled_date", "scheduled_time", "area", "road"],
	                       order_by="scheduled_date asc, creation asc", limit_page_length=10)
	for t in tasks:
		t.when = " ".join(x for x in (_d(t.scheduled_date), t.scheduled_time or "") if x)
		t.where = ", ".join(x for x in (t.road, t.area) if x)
	context.tasks = tasks
	context.tasks_done = frappe.db.count("HR Volunteer Task", {"volunteer_id": vid, "status": "Done"})

	context.trees_n = frappe.db.count("HR Tree", {"owner_volunteer_id": vid})
	trees = frappe.get_all("HR Tree", filters={"owner_volunteer_id": vid},
	                       fields=["name", "species", "site_id", "status", "condition", "last_watered"],
	                       order_by="modified desc", limit_page_length=12)
	for t in trees:
		t.watered = _d(t.last_watered)
	context.trees = trees

	cl = {"volunteer": vid}
	context.care_n = frappe.db.count("HR Care Log", cl)
	context.hours = round(flt(frappe.db.sql("select sum(hours) from `tabHR Care Log` where volunteer = %s", vid)[0][0]), 1)
	care = frappe.get_all("HR Care Log", filters=cl, fields=["log_date", "activity", "tree", "hours"],
	                      order_by="log_date desc, creation desc", limit_page_length=8)
	for c in care:
		c.day = _d(c.log_date)
	context.care = care

	visits = frappe.get_all("HR Visit", filters={"planned_date": [">=", today()], "volunteers_needed": [">", 0]},
	                        fields=["visit_id", "area", "service_type", "planned_date", "planned_time", "volunteers_needed", "status"],
	                        order_by="planned_date asc", limit_page_length=12)
	context.visits = []
	for v in visits:
		if str(v.status or "").lower() in OVER:
			continue
		v.when = " ".join(x for x in (_d(v.planned_date), v.planned_time or "") if x)
		context.visits.append(v)
	context.visits = context.visits[:6]
	asked = set(frappe.get_all("HR Application", {"volunteer": vid, "application_type": "Visit Request", "status": ["in", ["Pending", "Approved"]]}, pluck="visit"))
	for v in context.visits:
		v.asked = v.visit_id in asked

	reqs = frappe.get_all("HR Application", {"volunteer": vid},
	                      ["name", "application_type", "tree", "visit", "status", "application_date"], order_by="creation desc", limit_page_length=8)
	for r in reqs:
		r.what = ("Visit " + r.visit) if r.application_type == "Visit Request" else (("Tree " + r.tree) if r.tree else "Join Hasiru Ratha")
		r.day = _d(r.application_date)
	context.reqs = reqs

	context.volunteers_total = frappe.db.count("HR Volunteer", {"active": 1})
	context.volunteers_zone = frappe.db.count("HR Volunteer", {"active": 1, "primary_zone_id": vol.primary_zone_id}) if vol.primary_zone_id else 0
