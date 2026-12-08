# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt
"""Reusable QR-code helpers for Hasiru Ratha records."""

import frappe
from urllib.parse import quote

# Records whose QR page may be opened by anyone.
PUBLIC_DOCTYPES = {"HR Tree", "HR Visit", "HR Tree Report"}

# Records whose QR page requires a signed-in volunteer or admin.
MEMBER_DOCTYPES = {
	"HR Volunteer Task", "HR Volunteer", "HR Care Log",
	"HR Citizen Planting", "HR Site",
}

QR_DOCTYPES = PUBLIC_DOCTYPES | MEMBER_DOCTYPES


def qr_view_url(doctype, name):
	"""Stable, shareable URL for a record QR code."""
	return "{base}/qr-view?doctype={dt}&name={name}".format(
		base=frappe.utils.get_url().rstrip("/"),
		dt=quote(doctype or ""),
		name=quote(name or ""),
	)


def qr_label_url(doctype, name):
	"""Printable QR label for one record."""
	return "{base}/record-qr?doctype={dt}&name={name}".format(
		base=frappe.utils.get_url().rstrip("/"),
		dt=quote(doctype or ""),
		name=quote(name or ""),
	)


def is_public(doctype):
	return doctype in PUBLIC_DOCTYPES


def is_allowed(doctype):
	return doctype in QR_DOCTYPES
