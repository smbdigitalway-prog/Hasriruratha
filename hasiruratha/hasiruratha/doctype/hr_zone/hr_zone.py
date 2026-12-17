# Copyright (c) 2026, Hasiru Ratha and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document


class HRZone(Document):
	def validate(self):
		"""Every pin code is 6 digits and belongs to one zone only (that is how a place finds its zone)."""
		seen = set()
		for row in list(self.get("pincodes") or []):
			pin = re.sub(r"\D", "", row.pincode or "")
			if len(pin) != 6:
				frappe.throw(_("Row {0}: pin code must be 6 digits").format(row.idx))
			if pin in seen:
				self.remove(row)
				continue
			seen.add(pin)
			row.pincode = pin
			other = frappe.db.sql(
				"""select p.parent from `tabHR Zone Pincode` p where p.pincode = %s and p.parent != %s
				   and p.parenttype = 'HR Zone' limit 1""", (pin, self.name or ""))
			if other:
				frappe.throw(_("Pin code {0} is already in zone {1}. A pin code can be in one zone only.").format(pin, other[0][0]))
