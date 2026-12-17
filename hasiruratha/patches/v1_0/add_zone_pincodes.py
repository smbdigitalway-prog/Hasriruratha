# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Once: zones get pin codes, and places already saved with a pin code get their zone.

The pin codes below are a STARTING LIST for the seven first zones. Admin: open each HR Zone, check the list and
add or remove pin codes (a pin code can be in one zone only). Existing zones that already have pin codes are not touched."""
import frappe

START = {
	"Z-JAY-001": ["560011", "560041", "560069"],           # Jayanagar
	"Z-BSV-001": ["560004", "560019"],                     # Basavangudi
	"Z-JPN-001": ["560078"],                               # JP Nagar
	"Z-BTM-001": ["560029", "560034", "560095", "560068"], # BTM / Koramangala
	"Z-KAN-001": ["560062", "560082"],                     # Kanakapura
	"Z-BAN-001": ["560083", "560076"],                     # Bannerghatta
}
OUTER = "Z-OUT-001"


def execute():
	frappe.reload_doc("hasiruratha", "doctype", "hr_zone_pincode")
	frappe.reload_doc("hasiruratha", "doctype", "hr_zone")

	used = set(frappe.db.sql_list("select pincode from `tabHR Zone Pincode` where parenttype = 'HR Zone'"))
	for zone, pins in START.items():
		if not frappe.db.exists("HR Zone", zone):
			continue
		doc = frappe.get_doc("HR Zone", zone)
		if doc.get("pincodes"):
			continue
		for pin in pins:
			if pin not in used:
				doc.append("pincodes", {"pincode": pin})
				used.add(pin)
		doc.flags.ignore_permissions = True
		doc.save()

	# records that already have a pin code but no real zone
	from hasiruratha import zones
	for doctype, zfield in (("HR Site", "zone_id"), ("HR Volunteer", "primary_zone_id")):
		for r in frappe.get_all(doctype, filters={"pincode": ["is", "set"]}, fields=["name", "pincode", zfield]):
			if r.get(zfield) and r.get(zfield) != OUTER:
				continue
			zid = zones.zone_for_pincode(r.pincode)
			if zid:
				frappe.db.set_value(doctype, r.name, zfield, zid, update_modified=False)
	frappe.db.commit()
