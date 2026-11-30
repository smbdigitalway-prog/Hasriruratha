// Console additions (loaded with the hr-console page through hooks.py  page_js):
//  - "Photo of the sapling" -> "Photo of the spot"
//  - Assign a volunteer: a tree, a tree report OR a visit; volunteers listed nearest first with km; several can be ticked
//  - Plan a visit: volunteers (nearest first) can be ticked and are assigned in the same step
//  - Volunteer tasks card: status, volunteer's note and photo, so the admin can see the work
(function () {
	const VP = "hasiruratha.hasiruratha.page.hr_console.hr_volunteers";
	const CP = "hasiruratha.hasiruratha.page.hr_console.hr_console";
	const E = (x) => frappe.utils.escape_html(x == null ? "" : String(x));
	const SC = { Assigned: "#eab308", Accepted: "#2563eb", "On the way": "#7c3aed", Done: "#16a34a", "Could not complete": "#dc2626", Declined: "#dc2626" };
	const CSS = `.hv-list{max-height:260px;overflow:auto;border:1px solid var(--border-color);border-radius:8px}
	.hv-item{display:flex;gap:8px;padding:6px 10px;border-bottom:1px solid var(--border-color);cursor:pointer;align-items:center;font-size:13px}
	.hv-item:hover{background:var(--control-bg)}.hv-item .km{margin-left:auto;font-weight:600;white-space:nowrap}
	.hv-pick{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px;max-height:260px;overflow:auto;margin-top:6px}
	.hv-card{display:flex;gap:8px;border:2px solid var(--border-color);border-radius:8px;padding:6px;cursor:pointer;font-size:12px}
	.hv-card.sel{border-color:#16a34a}.hv-card img{width:56px;height:56px;object-fit:cover;border-radius:6px;background:#eee}
	.hv-tag{color:#fff;border-radius:6px;padding:0 6px;font-size:11px;margin-right:4px}
	.hv-t{display:flex;gap:10px;border:1px solid var(--border-color);border-radius:10px;padding:8px;margin-bottom:8px}
	.hv-t img{width:64px;height:64px;object-fit:cover;border-radius:6px;background:#eee}`;

	function simplePicker($el, kind, onPick) {
		let rows = [], tm;
		$el.html(`<input class="form-control input-sm hv-q" placeholder="${E(__("Search area, road, ID…"))}" style="margin-bottom:6px"><div class="hv-pick"></div>`);
		const norm = (r) => kind === "reports"
			? { ref: r.report_id, name: r.name, title: `${r.report_id} · ${r.issue_type}`, line: [r.road, r.area].filter(Boolean).join(", "), photo: r.photo, lat: r.lat, lng: r.lng, area: r.area, kind: "report" }
			: kind === "trees"
			? { ref: r.tree_id, title: `${r.tree_id}${r.species ? " · " + r.species : ""}`, line: [r.road, r.area].filter(Boolean).join(", "), photo: r.photo, lat: r.lat, lng: r.lng, area: r.area, kind: "tree" }
			: kind === "sites"
			? { ref: r.site_id, title: r.site_name, line: [r.road, r.area].filter(Boolean).join(", "), photo: r.photo, lat: r.lat, lng: r.lng, area: r.area, kind: "site" }
			: { ...r, kind: "visit" };
		const draw = () => $el.find(".hv-pick").html(rows.map((c, i) => `<div class="hv-card" data-i="${i}"><img src="${E(c.photo || "")}" alt=""><div><b>${E(c.title)}</b><br>${E(c.line || __("No area or road"))}<br><span class="text-muted">📍 ${c.lat ? (+c.lat).toFixed(4) + ", " + (+c.lng).toFixed(4) : __("No GPS (imported)")}</span></div></div>`).join("") || `<div class="text-muted">${__("Nothing found. Type an area or road.")}</div>`);
		const run = () => {
			const q = $el.find(".hv-q").val();
			const p = kind === "reports" ? frappe.xcall(`${CP}.find_reports`, { q }).then((r) => r)
				: kind === "visits" ? frappe.xcall(`${VP}.find_visits`, { q })
				: frappe.xcall(`${CP}.find_places`, { q, kind: kind === "sites" ? "sites" : "trees" }).then((r) => (kind === "sites" ? r.sites : r.trees));
			p.then((r) => { rows = (r || []).map(norm); draw(); });
		};
		$el.on("input", ".hv-q", () => { clearTimeout(tm); tm = setTimeout(run, 300); });
		$el.on("click", ".hv-card", function () { $el.find(".hv-card").removeClass("sel"); $(this).addClass("sel"); onPick(rows[$(this).data("i")]); });
		run();
		return { rows: () => rows, run, choose(fn) { const i = rows.findIndex(fn); if (i >= 0) { $el.find(".hv-card").eq(i).trigger("click"); } } };
	}

	// volunteers (nearest first) with tick boxes
	function volPanel($el, getNeeded) {
		const st = { ids: new Set() };
		const note = () => { const n = getNeeded ? getNeeded() : 0; $el.find(".hv-count").text(n ? __("{0} picked, {1} needed", [st.ids.size, n]) : __("{0} picked", [st.ids.size])); };
		$el.html(`<div class="text-muted small">${__("Pick a place above to see how far each volunteer is.")}</div>`);
		return {
			ids: () => [...st.ids],
			load(t) {
				st.ids.clear();
				$el.html(`<div class="text-muted small">${__("Loading volunteers…")}</div>`);
				frappe.xcall(`${VP}.volunteer_options`, { lat: t.lat, lng: t.lng, area: t.area }).then((rows) => {
					const gps = t.lat && t.lng;
					$el.html(`<div class="small text-muted" style="margin-bottom:4px">${gps ? __("Nearest first. Distance is measured from the volunteer's GPS, or from the centre of their area.") : `<span class="text-danger">${__("This place has no GPS (imported). Showing the same area first.")}</span>`} <b class="hv-count"></b></div>
					<div class="hv-list">${rows.map((v) => `<label class="hv-item"><input type="checkbox" value="${E(v.volunteer_id)}"> <span><b>${E(v.name)}</b> <span class="text-muted">${E(v.area)}${v.same_area ? " ★" : ""}</span>
					${v.mobile ? `<br><span class="text-muted">${E(v.mobile)}</span>` : ""}${v.has_email ? "" : ` <span class="text-danger small">${__("no email: will not be notified")}</span>`}</span>
					<span class="km">${v.km != null ? v.km + " km" : `<span class="text-muted">${__("location unknown")}</span>`}${v.open_tasks ? `<br><span class="text-muted small">${__("{0} open", [v.open_tasks])}</span>` : ""}</span></label>`).join("") || `<div class="hrc-empty">${__("No active volunteers.")}</div>`}</div>`);
					$el.find("input").on("change", function () { this.checked ? st.ids.add(this.value) : st.ids.delete(this.value); note(); });
					note();
				});
			},
			refresh: note,
		};
	}

	function patch(c) {
		if (!c || c._hv) return;
		c._hv = true;
		if (!$("#hv-style").length) $(`<style id="hv-style">${CSS}</style>`).appendTo("head");

		// 1) wording
		const pf = c.photo_field.bind(c);
		c.photo_field = (label, reqd, desc) => pf(label === __("Photo of the sapling") ? __("Photo of the spot") : label, reqd,
			desc || __("Photo of the exact place, with the road or a landmark in view. On a phone, choose Camera."));
		$(c.page.body).find('[data-act=assign] small').text(__("A tree, a report or a visit"));

		// 2) Assign a volunteer
		c.assignDialog = function (rep) {
			const st = { t: null };
			const d = new frappe.ui.Dialog({
				title: __("Assign a volunteer"), size: "large",
				fields: [
					{ fieldname: "mode", fieldtype: "Select", label: __("Assign to"), options: "A tree report\nA tree\nA visit", default: "A tree report" },
					{ fieldname: "pick", fieldtype: "HTML" },
					{ fieldname: "info", fieldtype: "HTML" },
					{ fieldname: "vols", fieldtype: "HTML" },
					{ fieldname: "sb", fieldtype: "Section Break" },
					{ fieldname: "scheduled_date", fieldtype: "Date", label: __("Date") },
					{ fieldname: "cb", fieldtype: "Column Break" },
					{ fieldname: "scheduled_time", fieldtype: "Data", label: __("Time"), default: "06:30" },
					{ fieldname: "sb2", fieldtype: "Section Break" },
					{ fieldname: "note", fieldtype: "Small Text", label: __("Note for the volunteer") },
				],
				primary_action_label: __("Assign"),
				primary_action: (v) => {
					const ids = vp.ids();
					if (!st.t) return frappe.msgprint(__("Choose the report, tree or visit first."));
					if (!ids.length) return frappe.msgprint(__("Tick at least one volunteer."));
					frappe.xcall(`${VP}.assign_task`, { kind: st.t.kind, ref: st.t.ref, volunteer_ids: ids, scheduled_date: v.scheduled_date, scheduled_time: v.scheduled_time, note: v.note }).then((r) => {
						d.hide();
						frappe.show_alert({ message: __("{0} volunteer(s) assigned and told{1}", [r.tasks.length, r.skipped ? __(", {0} already had it", [r.skipped]) : ""]), indicator: "green" });
						c.load(); c.loadTasks();
					});
				},
			});
			const vp = volPanel(d.fields_dict.vols.$wrapper);
			let pk;
			const mount = () => {
				st.t = null; d.fields_dict.info.$wrapper.empty(); vp.load({});
				const m = d.get_value("mode");
				pk = simplePicker(d.fields_dict.pick.$wrapper, m === "A tree" ? "trees" : m === "A visit" ? "visits" : "reports", (t) => {
					st.t = t;
					d.fields_dict.info.$wrapper.html(`<div class="hrp-ok">✓ <b>${E(t.title)}</b> · ${E(t.line || "")}</div>`);
					if (t.kind === "visit" || !(t.lat && t.lng)) frappe.xcall(`${VP}.target_info`, { kind: t.kind, ref: t.ref }).then((i) => vp.load(i)); else vp.load(t);
				});
				return pk;
			};
			d.fields_dict.mode.df.onchange = mount;
			d.show();
			pk = mount();
			if (rep) frappe.xcall(`${CP}.find_reports`, { q: rep }).then(() => { d.fields_dict.pick.$wrapper.find(".hv-q").val(rep).trigger("input"); setTimeout(() => pk.choose((x) => x.ref === rep || x.name === rep), 900); });
		};

		// 3) Plan a visit (volunteers in the same step)
		c.visitDialog = function (site) {
			const st = { site: null };
			const d = new frappe.ui.Dialog({
				title: __("Plan a visit"), size: "large",
				fields: [
					{ fieldname: "pick", fieldtype: "HTML" },
					{ fieldname: "info", fieldtype: "HTML" },
					{ fieldname: "planned_date", fieldtype: "Date", label: __("Date"), reqd: 1, default: frappe.datetime.get_today() },
					{ fieldname: "planned_time", fieldtype: "Data", label: __("Time"), default: "06:30" },
					{ fieldname: "service_type", fieldtype: "Select", label: __("What will volunteers do?"),
					  options: "Watering / follow-up\nNew plantation\nMaintenance visit\nTree Guard Needed\nTree Guard Removal\nSupport pole needed\nPesticide needed\nDebris cleanup", default: "Watering / follow-up" },
					{ fieldname: "volunteers_needed", fieldtype: "Int", label: __("Volunteers needed"), default: 2, change: () => vp.refresh() },
					{ fieldname: "vols", fieldtype: "HTML" },
					c.photo_field(__("Photo of the spot"), true, __("Needed as evidence. If the site already has a photo, it is used and you can skip this.")),
					{ fieldname: "notes", fieldtype: "Small Text", label: __("Notes") },
				],
				primary_action_label: __("Plan visit"),
				primary_action: (v, force) => {
					if (!st.site) return frappe.msgprint(__("Choose the site from the list first."));
					frappe.xcall(`${CP}.plan_visit`, { ...v, site_id: st.site.ref, force: force ? 1 : 0 }).then((r) => {
						if (r.already_planned) return frappe.confirm(__("A visit ({0}) is already planned for this site on that date. Plan another anyway?", [r.visit_id]), () => d.primary_action(v, true));
						const ids = vp.ids(), vid = r.visit_id || r.name || "";
						const done = () => { d.hide(); frappe.show_alert({ message: __("Visit planned"), indicator: "green" }); c.load(); c.loadTasks(); };
						if (!ids.length) return done();
						frappe.xcall(`${VP}.assign_task`, { kind: vid ? "visit" : "site", ref: vid || st.site.ref, volunteer_ids: ids, scheduled_date: v.planned_date, scheduled_time: v.planned_time, note: v.notes })
							.then((a) => { frappe.show_alert({ message: __("{0} volunteer(s) assigned and told", [a.tasks.length]), indicator: "green" }); done(); });
					});
				},
			});
			const vp = volPanel(d.fields_dict.vols.$wrapper, () => cint(d.get_value("volunteers_needed")));
			const pk = simplePicker(d.fields_dict.pick.$wrapper, "sites", (s) => {
				st.site = s;
				d.fields_dict.info.$wrapper.html(`<div class="hrp-ok">✓ <b>${E(s.title)}</b> · ${E(s.line || "")}</div>` + (s.photo ? "" : `<div class="hrp-warn">${__("This site has no photo yet. Attach one below.")}</div>`));
				d.set_df_property("photo_url", "reqd", s.photo ? 0 : 1);
				vp.load(s);
			});
			d.show();
			if (site) { d.fields_dict.pick.$wrapper.find(".hv-q").val(site).trigger("input"); setTimeout(() => pk.choose((x) => x.ref === site), 900); }
		};

		// 4) volunteer tasks card
		$(`<div class="hrc-card" id="hrc-tasks" style="margin-top:16px"><h5>${__("Volunteer tasks")}</h5><div id="hrc-tasklist"></div></div>`).insertAfter($(c.page.body).find("#hrc-cit"));
		c.loadTasks = function () {
			frappe.xcall(`${VP}.list_tasks`, { limit: 40 }).then((rows) => {
				$("#hrc-tasklist").html(rows.map((t) => `<div class="hv-t">${t.proof_photo ? `<a href="${E(t.proof_photo)}" target="_blank"><img src="${E(t.proof_photo)}"></a>` : t.spot_photo ? `<a href="${E(t.spot_photo)}" target="_blank"><img src="${E(t.spot_photo)}"></a>` : "<img alt=''>"}
					<div><span class="hv-tag" style="background:${SC[t.status] || "#6b7280"}">${E(__(t.status))}</span><b>${E(t.title)}</b>
					<div class="small">${E(t.volunteer_name || t.volunteer_id)} · ${E(t.task_type)}${t.scheduled_date ? " · " + E(t.scheduled_date) : ""}${t.distance_km ? " · " + t.distance_km + " km" : ""}</div>
					<div class="small text-muted">${E([t.road, t.area].filter(Boolean).join(", "))}</div>
					${t.volunteer_note ? `<div class="small">“${E(t.volunteer_note)}”</div>` : ""}
					<a class="small" href="/app/hr-volunteer-task/${encodeURIComponent(t.name)}">${__("Open")}</a></div></div>`).join("") || `<div class="hrc-empty">${__("No volunteer tasks yet.")}</div>`);
			});
		};
		const render = c.render.bind(c);
		c.render = function () { render(); c.loadTasks(); };
		c.loadTasks();
	}

	const pages = frappe.pages["hr-console"];
	if (!pages || !pages.on_page_load) { console.warn("hr_console_ext: hr-console page script not found"); return; }
	const orig = pages.on_page_load;
	pages.on_page_load = function (wrapper) { orig(wrapper); patch(wrapper.hrc); };
})();
