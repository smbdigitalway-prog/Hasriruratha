# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""
Photo storage optimisation (requirement 22).

Every image that is uploaded to the site (planting, reports, care logs, visits, volunteer tasks) is
shrunk once, right after it is saved: the long side is limited to MAX_SIDE pixels and JPEG / WebP
quality is lowered, which usually cuts a 4 to 8 MB phone photo to 200 to 400 KB. Photos are never
enlarged, and a file that does not get smaller is left alone. Any failure leaves the original file
as it was, so an upload can never be lost because of this step.

Optional: serve the files from S3 (see docs/PHOTO_STORAGE.md). This module works the same with the
local disk, and S3 apps that replace the file store see the smaller file only when they read it
back, so it is a local-disk step.
"""
import hashlib
import io
import os

import frappe

MAX_SIDE = 1600
JPEG_QUALITY = 80
MIN_BYTES = 250 * 1024          # smaller files are left alone
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")


def shrink_bytes(data, ext):
	"""Return (new_bytes, changed). Pure function: easy to test."""
	from PIL import Image, ImageOps

	ext = ext.lower()
	img = Image.open(io.BytesIO(data))
	img = ImageOps.exif_transpose(img)           # keep the phone's rotation, then drop EXIF
	w, h = img.size
	if max(w, h) > MAX_SIDE:
		scale = MAX_SIDE / float(max(w, h))
		img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
	out = io.BytesIO()
	if ext in (".jpg", ".jpeg"):
		img.convert("RGB").save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
	elif ext == ".webp":
		img.save(out, "WEBP", quality=JPEG_QUALITY, method=6)
	else:                                        # png
		img.save(out, "PNG", optimize=True)
	new = out.getvalue()
	return (new, True) if len(new) < len(data) else (data, False)


def optimise_upload(doc, method=None):
	"""doc_events File.after_insert: shrink a freshly saved image on the local disk."""
	try:
		if doc.is_folder or doc.is_remote_file or not doc.file_name:
			return
		ext = os.path.splitext(doc.file_name)[1].lower()
		if ext not in IMAGE_EXT or (doc.file_size or 0) < MIN_BYTES:
			return
		path = doc.get_full_path()
		if not os.path.isfile(path):
			return
		with open(path, "rb") as f:
			data = f.read()
		new, changed = shrink_bytes(data, ext)
		if not changed:
			return
		with open(path, "wb") as f:
			f.write(new)
		frappe.db.set_value("File", doc.name, {"file_size": len(new), "content_hash": hashlib.md5(new).hexdigest()},
		                    update_modified=False)
	except Exception:
		frappe.log_error(title="Hasiruratha: photo shrink skipped")
