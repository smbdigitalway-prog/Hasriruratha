"""Bring the website blocks that live in the database up to date with website_content/blocks/ (live Impact numbers,
sign-in strip). Only the HTML of the named Web Templates is replaced; the page, its order and every value stay as they are.
  bench --site <site> execute hasiruratha.patches.v1_0.refresh_block_templates.execute
"""
import os

import frappe

NAMES = {"HR Block Impact": "hr_block_impact.html", "HR Block Login": "hr_block_login.html", "HR Block Actions": "hr_block_actions.html"}


def execute():
	base = frappe.get_app_path("hasiruratha", "website_content", "blocks")
	for name, fname in NAMES.items():
		if not frappe.db.exists("Web Template", name):
			continue
		with open(os.path.join(base, fname), encoding="utf-8") as fh:
			html = fh.read()
		frappe.db.set_value("Web Template", name, "template", html)
	frappe.clear_cache()
