"""Volunteers for the Console: who is nearby, assigning (tree / tree report / visit), telling the volunteer, and the
volunteer's own task page (/my-tasks).

Uses your real doctypes: HR Volunteer (volunteer_id, volunteer_name, area, active), HR Site, HR Tree, HR Tree Report, HR Visit.
Optional HR Volunteer fields are found by name: email (email, email_id, gmail, user...), mobile, latitude/longitude.
A volunteer with no GPS of their own is measured from the centre of their area (average of the sites in that area).
"""
import base64

import frappe
from frappe import _
from frappe.utils import cint, flt, get_url, formatdate, now_datetime

from hasiruratha import api
from hasiruratha.hasiruratha.doctype.hr_site import hr_site as hs

TASK, VOL = "HR Volunteer Task", "HR Volunteer"
OPEN = ["Assigned", "Accepted", "On the way"]
CLOSED = ["Declined", "Could not complete", "Done"]
EMAIL = ("email", "email_id", "gmail", "google_email", "volunteer_email", "user_email", "user")
MOBILE = ("mobile", "mobile_no", "phone", "mobile_number", "contact_number")
LAT, LNG = ("gps_lat", "latitude", "lat"), ("gps_lng", "longitude", "lng")
MAX_PHOTO = 3 * 1024 * 1024


def _has(dt, names):
	meta = frappe.get_meta(dt)
	return next((n for n in names if meta.has_field(n)), None)


def _cols():
	return {"email": _has(VOL, EMAIL), "mobile": _has(VOL, MOBILE), "lat": _has(VOL, LAT), "lng": _has(VOL, LNG)}


def _volunteers():
	c = _cols()
	extra = [v for v in c.values() if v]
	rows = frappe.get_all(VOL, filters={"active": 1}, fields=["volunteer_id", "volunteer_name", "area"] + extra, limit_page_length=0)
	for r in rows:
		r["_email"] = (r.get(c["email"]) if c["email"] else "") or ""
		r["_mobile"] = (r.get(c["mobile"]) if c["mobile"] else "") or ""
		r["_lat"] = flt(r.get(c["lat"])) if c["lat"] else 0
		r["_lng"] = flt(r.get(c["lng"])) if c["lng"] else 0
	return rows


def _centres():
	rows = frappe.db.sql("""select lower(area) a, avg(gps_lat) la, avg(gps_lng) ln from `tabHR Site`
		where status != 'Merged' and ifnull(area,'') != '' and ifnull(gps_lat,0) != 0 and ifnull(gps_lng,0) != 0 group by lower(area)""", as_dict=True)
	return {r.a: (flt(r.la), flt(r.ln)) for r in rows}


def _distance(v, lat, lng, centres):
	"""(km, source) from the volunteer to the point; (None, '') when unknown."""
	if not (lat and lng):
		return None, ""
	if v["_lat"] and v["_lng"]:
		return round(hs.haversine(lat, lng, v["_lat"], v["_lng"]) / 1000, 1), "GPS"
	c = centres.get((v.get("area") or "").strip().lower())
	if c:
		return round(hs.haversine(lat, lng, c[0], c[1]) / 1000, 1), "area centre"
	return None, ""


@frappe.whitelist()
def volunteer_options(lat=None, lng=None, area=None):
	"""Active volunteers with distance (km) from the place, nearest first."""
	hs._require_admin()
	lat, lng, area = flt(lat), flt(lng), (area or "").strip().lower()
	centres = _centres()
	busy = {r.volunteer_id: r.n for r in frappe.db.sql(
		"select volunteer_id, count(*) n from `tabHR Volunteer Task` where status in ('Assigned','Accepted','On the way') group by volunteer_id", as_dict=True)}
	out = []
	for v in _volunteers():
		km, src = _distance(v, lat, lng, centres)
		out.append({"volunteer_id": v.volunteer_id, "name": v.volunteer_name or v.volunteer_id, "area": v.area or "", "mobile": v["_mobile"],
		            "has_email": bool(v["_email"]), "km": km, "source": src, "same_area": bool(area and (v.area or "").strip().lower() == area),
		            "open_tasks": busy.get(v.volunteer_id, 0)})
	out.sort(key=lambda r: (r["km"] is None, r["km"] or 0, not r["same_area"], r["name"]))
	return out


def _site(sid):
	return frappe.db.get_value("HR Site", sid, ["name", "road", "area", "gps_lat", "gps_lng", "photo_url"], as_dict=True) if sid else None


def _target(kind, ref):
	t = frappe._dict(kind=kind, ref=ref, site_id="", tree_id="", report_id="", visit_id="", area="", road="", lat=0, lng=0, photo="", title="")
	if kind == "report":
		r = frappe.db.get_value("HR Tree Report", {"report_id": ref}, ["report_id", "tree_id", "site_id", "area", "road", "gps_lat", "gps_lng", "issue_type", "photo_url"], as_dict=True)
		if not r:
			frappe.throw(_("Report {0} not found").format(ref))
		t.update(task_type="Tree report", title=f"{r.issue_type or 'Tree report'} ({r.report_id})", report_id=r.report_id, tree_id=r.tree_id or "",
		         site_id=r.site_id or "", area=r.area or "", road=r.road or "", lat=flt(r.gps_lat), lng=flt(r.gps_lng), photo=r.photo_url or "")
	elif kind == "tree":
		r = frappe.db.get_value("HR Tree", {"tree_id": ref}, ["tree_id", "site_id", "gps_lat", "gps_lng", "photo_url", "species"], as_dict=True)
		if not r:
			frappe.throw(_("Tree {0} not found").format(ref))
		t.update(task_type="Tree care", title=f"Care for tree {r.tree_id}" + (f" ({r.species})" if r.species else ""), tree_id=r.tree_id,
		         site_id=r.site_id or "", lat=flt(r.gps_lat), lng=flt(r.gps_lng), photo=r.photo_url or "")
	elif kind in ("visit", "site"):
		sid, vid = ref, ""
		if kind == "visit":
			r = frappe.db.get_value("HR Visit", {"visit_id": ref}, ["visit_id", "site_id"], as_dict=True)
			if not r:
				frappe.throw(_("Visit {0} not found").format(ref))
			sid, vid = r.site_id, r.visit_id
		t.update(task_type="Visit", visit_id=vid, site_id=sid or "")
	else:
		frappe.throw(_("Unknown kind"))
	s = _site(t.site_id)
	if s:
		t.area, t.road = t.area or s.area or "", t.road or s.road or ""
		t.lat, t.lng = t.lat or flt(s.gps_lat), t.lng or flt(s.gps_lng)
		t.photo = t.photo or s.photo_url or ""
		if kind in ("visit", "site"):
			t.title = f"Visit: {s.name}"
	return t


@frappe.whitelist()
def target_info(kind, ref):
	hs._require_admin()
	t = _target(kind, ref)
	return dict(lat=t.lat or None, lng=t.lng or None, area=t.area, road=t.road, title=t.title, has_gps=bool(t.lat and t.lng))


@frappe.whitelist(methods=["POST"])
def assign_task(kind, ref, volunteer_ids, scheduled_date=None, scheduled_time=None, note=None):
	"""kind: report | tree | visit | site.  Creates one task per volunteer and tells each of them."""
	hs._require_admin()
	ids = frappe.parse_json(volunteer_ids) if isinstance(volunteer_ids, str) else volunteer_ids
	if not ids:
		frappe.throw(_("Pick at least one volunteer"))
	t = _target(kind, ref)
	vols = {v.volunteer_id: v for v in _volunteers()}
	centres = _centres()
	made, skipped = [], 0
	for vid in ids:
		v = vols.get(vid)
		if not v:
			skipped += 1
			continue
		if frappe.db.exists(TASK, {"volunteer_id": vid, "status": ["in", OPEN], "task_type": t.task_type, "title": t.title}):
			skipped += 1
			continue
		km, src = _distance(v, t.lat, t.lng, centres)
		doc = frappe.get_doc(dict(doctype=TASK, task_type=t.task_type, title=t.title, volunteer_id=vid, volunteer_name=v.volunteer_name, status="Assigned",
		                          scheduled_date=scheduled_date or None, scheduled_time=scheduled_time or None, area=t.area, road=t.road,
		                          gps_lat=t.lat or None, gps_lng=t.lng or None, site_id=t.site_id, tree_id=t.tree_id, report_id=t.report_id,
		                          visit_id=t.visit_id, distance_km=km, distance_source=src, admin_note=note, spot_photo=t.photo,
		                          assigned_by=frappe.session.user, assigned_on=now_datetime())).insert(ignore_permissions=True)
		made.append(doc.name)
		_tell_volunteer(doc, v)
	if made and kind in ("report", "tree"):    # keep the existing "assigned volunteer" shown on the report / tree
		first = frappe.db.get_value(TASK, made[0], "volunteer_id")
		try:
			if kind == "report":
				api.assign_tree_report({"report_id": ref, "volunteer_id": first})
			else:
				api.assign_tree({"tree_id": ref, "volunteer_id": first})
		except Exception:
			frappe.log_error(title="Hasiru Ratha: legacy assign failed")
	return {"success": True, "tasks": made, "skipped": skipped}


def _tell_volunteer(task, v):
	link = get_url("/my-tasks")
	when = f" on {formatdate(task.scheduled_date)}" + (f" at {task.scheduled_time}" if task.scheduled_time else "") if task.scheduled_date else ""
	where = ", ".join(x for x in (task.road, task.area) if x) or "see the map link"
	maps = f"https://www.google.com/maps?q={task.gps_lat},{task.gps_lng}" if task.gps_lat else ""
	subject = f"Hasiru Ratha: new task - {task.task_type.lower()}"
	body = (f"<p>Hello {frappe.utils.escape_html(v.volunteer_name or '')},</p><p>You have been assigned: <b>{frappe.utils.escape_html(task.title)}</b>{when}.</p>"
	        f"<p><b>Place:</b> {frappe.utils.escape_html(where)}" + (f' (<a href="{maps}">open map</a>)' if maps else "")
	        + (f"<br><b>About {task.distance_km} km from you</b>" if task.distance_km else "") + "</p>"
	        + (f"<p><b>Note from the team:</b> {frappe.utils.escape_html(task.admin_note)}</p>" if task.admin_note else "")
	        + f'<p><a href="{link}">Open My tasks</a> to accept it, update the status and upload a photo.</p>')
	try:
		if v["_email"]:
			frappe.sendmail(recipients=[v["_email"]], subject=subject, message=body)
			if frappe.db.exists("User", v["_email"]):
				frappe.get_doc(dict(doctype="Notification Log", for_user=v["_email"], type="Alert", subject=subject, document_type=TASK, document_name=task.name)).insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="Hasiru Ratha: could not notify volunteer")


@frappe.whitelist()
def find_visits(q=None):
	"""Planned visits as cards (for Assign a volunteer)."""
	hs._require_admin()
	rows = frappe.get_all("HR Visit", {"status": ["in", ["Planned", "Scheduled"]]}, ["visit_id", "site_id", "planned_date", "status"], order_by="planned_date asc", limit_page_length=60)
	out, q = [], (q or "").strip().lower()
	for r in rows:
		s = _site(r.site_id) or frappe._dict()
		line = ", ".join(x for x in (s.get("road"), s.get("area")) if x)
		if q and q not in (f"{r.visit_id} {r.site_id} {line}").lower():
			continue
		out.append({"ref": r.visit_id, "title": f"{r.visit_id} · {r.planned_date}", "line": line, "photo": s.get("photo_url") or "",
		            "lat": flt(s.get("gps_lat")) or None, "lng": flt(s.get("gps_lng")) or None, "area": s.get("area") or "", "status": r.status})
	return out


@frappe.whitelist()
def list_tasks(limit=40):
	hs._require_admin()
	return frappe.get_all(TASK, fields=["name", "task_type", "title", "volunteer_id", "volunteer_name", "status", "scheduled_date", "area", "road",
	                                    "distance_km", "volunteer_note", "proof_photo", "spot_photo", "modified"],
	                      order_by="modified desc", limit_page_length=cint(limit) or 40)


# ───────────────────────── the volunteer's side (/my-tasks) ─────────────────────────
def _me():
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in"), frappe.PermissionError)
	c = _cols()
	if not c["email"]:
		frappe.throw(_("HR Volunteer has no email field. Add one (field name: email) so volunteers can log in."))
	vid = frappe.db.get_value(VOL, {c["email"]: frappe.session.user}, "volunteer_id")
	if not vid:
		frappe.throw(_("No volunteer is linked to {0}. Log in with the Gmail you joined with.").format(frappe.session.user), frappe.PermissionError)
	return vid


@frappe.whitelist()
def my_tasks():
	vid = _me()
	c = _cols()
	v = frappe.db.get_value(VOL, {"volunteer_id": vid}, ["volunteer_name"] + ([c["lat"]] if c["lat"] else []), as_dict=True)
	tasks = frappe.get_all(TASK, {"volunteer_id": vid}, ["name", "task_type", "title", "status", "scheduled_date", "scheduled_time", "area", "road", "gps_lat", "gps_lng",
	                       "distance_km", "admin_note", "volunteer_note", "proof_photo", "spot_photo"], order_by="creation desc", limit_page_length=100)
	return {"volunteer": v.volunteer_name or vid, "can_share_location": bool(c["lat"] and c["lng"]), "tasks": tasks}


@frappe.whitelist(methods=["POST"])
def update_task(name, status, note=None, photo=None):
	vid = _me()
	task = frappe.get_doc(TASK, name)
	if task.volunteer_id != vid:
		frappe.throw(_("This task is not assigned to you"), frappe.PermissionError)
	if status not in ("Accepted", "On the way", "Done", "Could not complete", "Declined"):
		frappe.throw(_("Unknown status"))
	if status == "Done" and not (photo or task.proof_photo):
		frappe.throw(_("Add a photo as proof before marking Done"))
	if photo:
		data = base64.b64decode(photo.split(",", 1)[1] if photo.startswith("data:") else photo)
		if len(data) > MAX_PHOTO:
			frappe.throw(_("Photo is too large (max 3 MB)"))
		f = frappe.get_doc(dict(doctype="File", file_name=f"{task.name}-proof.jpg", attached_to_doctype=TASK, attached_to_name=task.name,
		                        attached_to_field="proof_photo", content=data, is_private=0)).insert(ignore_permissions=True)
		task.proof_photo = f.file_url
	task.status = status
	if note:
		task.volunteer_note = note
	if status == "Done":
		task.completed_on = now_datetime()
	task.save(ignore_permissions=True)
	try:
		u = task.assigned_by
		if u and frappe.db.exists("User", u):
			frappe.get_doc(dict(doctype="Notification Log", for_user=u, type="Alert", document_type=TASK, document_name=task.name,
			                    subject=f"{task.volunteer_name}: {task.title} is now {status}")).insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="Hasiru Ratha: could not notify admin")
	return True


@frappe.whitelist(methods=["POST"])
def set_my_location(lat, lng):
	vid = _me()
	c = _cols()
	if not (c["lat"] and c["lng"]):
		return False
	frappe.db.set_value(VOL, {"volunteer_id": vid}, {c["lat"]: flt(lat, 6), c["lng"]: flt(lng, 6)})
	return True
