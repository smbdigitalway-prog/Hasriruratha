// Copyright (c) 2026, Hasiru Ratha and contributors
// For license information, please see license.txt

frappe.ui.form.on("HR Tree Report", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("QR code"), () => {
			window.open("/record-qr?doctype=" + encodeURIComponent("HR Tree Report") + "&name=" + encodeURIComponent(frm.doc.name), "_blank");
		}, __("Actions"));
	},
});
