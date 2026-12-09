// Adds a "QR code" button to every Hasiru Ratha form that has a QR page (HR Tree, HR Visit and
// HR Tree Report already have their own). Loaded through doctype_js in hooks.py.
(function () {
	if (!window.frappe || !frappe.ui || !frappe.ui.form || frappe.hr_qr_registered) return;
	frappe.hr_qr_registered = true;
	["HR Volunteer Task", "HR Citizen Planting", "HR Care Log", "HR Volunteer", "HR Request", "HR Citizen Report", "HR Site"].forEach(function (dt) {
		frappe.ui.form.on(dt, {
			refresh: function (frm) {
				if (frm.is_new()) return;
				frm.add_custom_button(__("QR code (status)"), function () {
					window.open("/record-qr?doctype=" + encodeURIComponent(dt) + "&name=" + encodeURIComponent(frm.doc.name), "_blank");
				}, __("Actions"));
			},
		});
	});
})();
