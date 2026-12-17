app_name = "hasiruratha"
app_title = "Hasiruratha"
app_publisher = "Hasiru Ratha"
app_description = "Hasiru Ratha plantation tracker - sites, trees, visits, volunteers"
app_email = "hello@hasiruratha.example"
app_license = "mit"

# Frappe v15 / v16
required_apps = []

# Serve the volunteer app at  /hasiruratha  (full-screen, no website navbar)
page_renderer = ["hasiruratha.renderer.HasirurathaRenderer"]
before_request = ["hasiruratha.renderer.desk_guard"]

# Volunteers work in the Desk too: read everything, change only their own trees (see permissions.py)
has_permission = {"HR Tree": "hasiruratha.permissions.tree_has_permission"}
boot_session = "hasiruratha.permissions.boot_session"

# Create roles, settings and the starter zones on install and after every migrate (idempotent)
after_install = "hasiruratha.install.after_install"
after_migrate = "hasiruratha.install.after_install"


# keep the citizen's copy of a report / volunteer request in step with the real record
doc_events = {
	"User": {"validate": "hasiruratha.permissions.set_volunteer_home"},
	# every uploaded photo is shrunk once so storage stays small (requirement 22)
	"File": {"after_insert": "hasiruratha.photos.optimise_upload"},
	"HR Tree Report": {"on_update": "hasiruratha.citizen_forms.sync_report_status"},
	# the zone follows the pin code (only fills an empty zone or the catch-all 'Outer Areas')
	"HR Site": {"validate": "hasiruratha.zones.set_zone_from_pincode"},
	"HR Request": {"validate": "hasiruratha.zones.set_zone_from_pincode"},
	# the numbers on the home page follow the records at once
	"HR Tree": {"after_insert": "hasiruratha.website.bust_numbers", "on_update": "hasiruratha.website.bust_numbers", "on_trash": "hasiruratha.website.bust_numbers"},
	"HR Care Log": {"after_insert": "hasiruratha.website.bust_numbers", "on_trash": "hasiruratha.website.bust_numbers"},
	"HR Volunteer": {"validate": "hasiruratha.zones.set_zone_from_pincode", "after_insert": "hasiruratha.website.bust_numbers", "on_update": "hasiruratha.website.bust_numbers", "on_trash": "hasiruratha.website.bust_numbers"},
}

# QR code button on every form that has a QR page
doctype_js = {
	"HR Volunteer Task": "public/js/hr_qr_button.js",
	"HR Citizen Planting": "public/js/hr_qr_button.js",
	"HR Care Log": "public/js/hr_qr_button.js",
	"HR Volunteer": "public/js/hr_qr_button.js",
	"HR Request": "public/js/hr_qr_button.js",
	"HR Citizen Report": "public/js/hr_qr_button.js",
	"HR Site": "public/js/hr_qr_button.js",
}

# Website (design handoff v1): the HR … Web Templates share one stylesheet and a few data helpers
web_include_css = ["/assets/hasiruratha/css/hr_website.css"]

# Desk: send admins / volunteers from the empty v16 "Desktop" to their own workspace
app_include_js = ["/assets/hasiruratha/js/hr_desk.js"]
jinja = {"methods": [
	"hasiruratha.website.hr_impact",
	"hasiruratha.website.hr_gate",
	"hasiruratha.website.hr_diary",
	"hasiruratha.website.hr_blog_posts",
	"hasiruratha.website.hr_links",
	"hasiruratha.website.hr_account",
	"hasiruratha.website.hr_home_route",
]}

# the old dashboard page from the first version of the app is retired
website_redirects = [
	{"source": "/dashboard", "target": "/volunteer"},
	# the old "Become a volunteer" web form is retired: there is one volunteer sign-up (email code, volunteer ID, area, road, availability)
	{"source": "/become-a-volunteer(/new)?/?", "target": "/volunteer-signup"},
]
page_js = {"hr-console": "public/js/hr_console_ext.js"}
