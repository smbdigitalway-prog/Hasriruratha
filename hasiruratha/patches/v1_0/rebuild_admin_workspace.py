# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Once: the admin workspace gets a clear layout, so an admin knows where to go.

Sections, top to bottom: Overview (cards and charts) / Needs your action / Field work / People / Zones and places /
What citizens and volunteers see (the public pages, to check how they look) / Setup.
Nothing is deleted: shortcuts, cards and charts that exist stay; missing shortcuts are added; only the page layout
(the order and the headings) is rebuilt. Frappe shows a shortcut only to people who may open it."""
import json

import frappe
from frappe.utils import random_string

from hasiruratha.permissions import ADMIN_WORKSPACE


def _dt(label, doctype, color="Grey", **kw):
	return (label, dict(type="DocType", link_to=doctype, doc_view="List", color=color, **kw))


def _url(label, url, color="Green"):
	return (label, dict(type="URL", url=url, color=color))


SECTIONS = [
	("Needs your action", [
		_dt("Citizen Plantings", "HR Citizen Planting", "Green"),
		_dt("Citizen Reports", "HR Citizen Report", "Orange"),
		_dt("Volunteer Applications", "HR Application", "Blue"),
		_dt("Requests", "HR Request", "Blue"),
		_dt("Duplicate Reports", "HR Duplicate Report", "Red"),
		_dt("Tree Reports", "HR Tree Report", "Orange"),
		_dt("Deleted Sites", "HR Deleted Site", "Red"),
	]),
	("Field work", [
		_dt("Spots & Stretches", "HR Site", "Green"),
		_dt("Trees", "HR Tree", "Green"),
		_dt("Visits", "HR Visit", "Blue"),
		_dt("Care Log", "HR Care Log", "Blue"),
		_dt("Volunteer Tasks", "HR Volunteer Task", "Blue"),
		_dt("Watering Routes", "HR Route", "Grey"),
		_dt("Events", "HR Event", "Green"),
		_dt("Green Diary", "HR Diary Entry", "Purple"),
	]),
	("People", [
		_dt("Volunteers", "HR Volunteer", "Blue"),
		_dt("Volunteer Applications", "HR Application", "Blue"),
		_dt("Internship Applications", "HR Internship Application", "Grey"),
	]),
	("Zones and places", [
		_dt("Zones (with pin codes)", "HR Zone", "Green"),
		_dt("Areas", "HR Area"), _dt("Roads", "HR Road"), _dt("Landmarks", "HR Landmark"),
		_dt("Tree Species", "HR Species", "Green"), _dt("Conditions", "HR Condition"),
	]),
	("What citizens and volunteers see", [
		_url("Citizen home", "/citizen-home"), _url("Plant a tree (citizen)", "/plant"), _url("Report a tree (citizen)", "/report"),
		_url("My status (citizen)", "/my-status"), _url("Volunteer home", "/volunteer"), _url("Volunteer sign-up", "/volunteer-signup"),
		_url("Tree map", "/trees"), _url("Impact page", "/impact", "Blue"),
	]),
	("Setup", [
		("Console", dict(type="Page", link_to="hr-console", color="Green")),
		("Dashboard", dict(type="Dashboard", link_to="Hasiru Ratha", color="Blue")),
		("Settings", dict(type="DocType", link_to="Hasiruratha Settings", doc_view="", color="Grey")),
		_dt("Login history (devices)", "HR Device Login"),
	]),
]
CARDS = ["Open Duplicate Reports", "Requests Needing Review", "Sites Needing Review", "Citizen Reports To Review",
         "Citizen Plantings To Review", "Volunteer Applications Pending", "Open Tree Reports", "Active Volunteers"]


def _header(text):
	return {"id": random_string(10), "type": "header", "data": {"text": '<span class="h4">%s</span>' % text, "col": 12}}


def _ok(kw):
	t = kw.get("type")
	if t == "DocType":
		return bool(frappe.db.exists("DocType", kw["link_to"]))
	if t == "Dashboard":
		return bool(frappe.db.exists("Dashboard", kw["link_to"]))
	if t == "Page":
		return bool(frappe.db.exists("Page", kw["link_to"]))
	return True


def execute():
	if not frappe.db.exists("Workspace", ADMIN_WORKSPACE):
		return
	ws = frappe.get_doc("Workspace", ADMIN_WORKSPACE)
	have = {s.label for s in ws.shortcuts}
	blocks = [_header("Overview")]

	have_cards = {c.number_card_name for c in ws.number_cards}
	for c in CARDS:
		if c in have_cards or frappe.db.exists("Number Card", c):
			if c not in have_cards:
				ws.append("number_cards", {"number_card_name": c, "label": c})
			blocks.append({"id": random_string(10), "type": "number_card", "data": {"number_card_name": c, "col": 3}})
	for ch in [c.chart_name for c in ws.charts][:4]:
		blocks.append({"id": random_string(10), "type": "chart", "data": {"chart_name": ch, "col": 6}})

	for title, items in SECTIONS:
		shown = []
		for label, kw in items:
			if not _ok(kw):
				continue
			if label not in have:
				ws.append("shortcuts", {"label": label, **kw})
				have.add(label)
			shown.append(label)
		if not shown:
			continue
		blocks.append(_header(title))
		for label in shown:
			blocks.append({"id": random_string(10), "type": "shortcut", "data": {"shortcut_name": label, "col": 3}})

	ws.content = json.dumps(blocks)
	ws.flags.ignore_permissions = True
	ws.flags.ignore_links = True
	ws.save()
