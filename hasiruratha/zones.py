# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Zones that grow by themselves.

The first zones (Jayanagar, JP Nagar, Kanakapura ...) are fixed. When someone plants a tree, or a volunteer joins, from a
place that none of them covers (Electronic City, Chikkathogur ...), the app makes a new HR Zone named after the place.
The areas and roads typed there then go into that zone (masters.ensure_links does that), so the zone page lists them all.
An admin can rename or merge the zone later; the zone description says it was made automatically.

Guards against spam: only inside the Bengaluru region, at most DAILY_LIMIT new zones a day, a name must look like a place.
"""
import re

import frappe
from frappe import _

from hasiruratha import masters

LAT, LNG = (12.70, 13.30), (77.30, 77.95)      # the Bengaluru region
DAILY_LIMIT = 5
OUTER = "Z-OUT-001"                              # "Outer Areas": the catch-all zone
_TAIL = re.compile(r"\s+(phase|stage|block|sector|extension|ext|layout|cross|main)\b.*$|\s+\d+(st|nd|rd|th)\b.*$", re.I)


def broad(name):
	"""'Electronic City Phase 1' -> 'Electronic City'."""
	name = masters.clean(name)
	return _TAIL.sub("", name).strip() or name


def _code(name):
	letters = re.sub(r"[^A-Za-z]", "", name).upper()
	return (letters[:3] or "NEW").ljust(3, "X")


def find_zone(name):
	"""An existing zone with this name (any capitals), or None."""
	low = masters.clean(name).lower()
	for z in frappe.get_all("HR Zone", ["name", "zone_name"]):
		if (z.zone_name or "").strip().lower() == low:
			return z.name
	return None


def create_zone(name, source="a citizen's location"):
	"""Existing or new zone id for `name`. Returns None when the name is not usable or today's limit is used up."""
	name = broad(name)
	if len(name) < 3 or not re.search(r"[A-Za-z]", name) or len(name) > 60:
		return None
	hit = find_zone(name)
	if hit:
		return hit
	cache = frappe.cache() if callable(frappe.cache) else frappe.cache
	n = cache.get_value("hr_new_zones_today") or 0
	if n >= DAILY_LIMIT:
		return None
	cache.set_value("hr_new_zones_today", n + 1, expires_in_sec=86400)
	code, i = _code(name), 1
	while frappe.db.exists("HR Zone", "Z-%s-%03d" % (code, i)):
		i += 1
	zid = "Z-%s-%03d" % (code, i)
	frappe.get_doc({"doctype": "HR Zone", "zone_id": zid, "zone_name": name, "group_id": "GRP-001", "active": 1,
	                "description": _("Made automatically from {0}. Admin: please check the name, rename or merge if needed.").format(source)
	                }).insert(ignore_permissions=True)
	return zid


def _locality(lat, lng):
	"""Name of the locality at this point, from OpenStreetMap. '' when it cannot be found."""
	import requests
	try:
		j = requests.get("https://nominatim.openstreetmap.org/reverse",
		                 params={"format": "jsonv2", "lat": lat, "lon": lng, "zoom": 14, "addressdetails": 1},
		                 headers={"User-Agent": "HasiruRatha/1.0 (plantation tracker)"}, timeout=6).json()
	except Exception:
		return ""
	a = j.get("address") or {}
	return a.get("suburb") or a.get("city_district") or a.get("neighbourhood") or a.get("town") or a.get("village") or ""


def zone_for_new_place(lat, lng, area=""):
	"""For a spot that no zone covers: {zone_id, zone_name, zone_note}, or None to stay with 'Outer Areas'."""
	try:
		lat, lng = float(lat), float(lng)
	except (TypeError, ValueError):
		return None
	if not (LAT[0] <= lat <= LAT[1] and LNG[0] <= lng <= LNG[1]):
		return None
	name = _locality(lat, lng) or area
	zid = create_zone(name) if name else None
	if not zid:
		return None
	return {"zone_id": zid, "zone_name": frappe.db.get_value("HR Zone", zid, "zone_name"),
	        "zone_note": "New place: zone '%s' was made from the location. Admin please confirm." % broad(name)}
