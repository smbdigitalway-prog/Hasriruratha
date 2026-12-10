# Requirements status (all 22 points + the 2 extra asks)

Checked against this zip on 10 Dec 2026. Done = built and present in the code. After deploying, run Migrate and walk through the list on the live site once.

| # | Requirement | Status | Where / note |
|---|-------------|--------|--------------|
| 1 | Website built with Frappe website builder | Done | Web Page /hasiru-ratha from HR Block web templates; HR Navbar and HR Footer |
| 2 | Application integrated into the website | Done | /request, /plant, /report, /trees, /events, /impact, /my-trees |
| 3 | Citizen can raise a new-sapling or maintenance request; location may be new or duplicate | Done | HR Request, HR Citizen Planting, HR Citizen Report |
| 4 | Duplicate check with photos of nearest saplings; admin can delete | Done | Nearby cards with photos; HR Duplicate Report, HR Deleted Site, bulk delete |
| 5 | All features mobile compliant and tested | In progress | Built mobile first; QR scan and live site checked on a phone. Full phone test of every page still to do |
| 6 | GPS accurate enough to avoid duplicates | In progress | Accuracy shown, 25 m / 30 m duplicate rules, care GPS refused above 50 m. Real accuracy depends on the phone, so field-test it |
| 7 | Request from location or PIN marker; address auto-resolves and is editable (road, area, pin code, door/cross/main) | Done | /request, /plant, /report |
| 8 | Spot linked to Stretch, Road, Area and Zone | Done | HR Site, HR Road, HR Area, HR Zone |
| 9 | Admin can edit details except GPS | Done | GPS fields lock once captured (HR Site, HR Tree, HR Request) |
| 10 | Citizens see all maintained locations on a map | Done | /trees |
| 11 | Map click shows details, photograph and the volunteer / caretaker | Done | Caretaker first name now shown (this update); never phone or email |
| 12 | Email and phone from a citizen reporting; no volunteer registration needed | Done | Both come from the citizen sign-in and are stored on the request |
| 13 | Register-with-Hasiruratha link: name, mobile, email, address, road, area, zone dropdown, pin code, all mandatory | Done | /volunteer-signup (email code, volunteer ID, admin approval) |
| 14 | Volunteer adopts a sapling in their neighbourhood; admin can assign a volunteer | Done | Adopt this tree on the map; assign in Desk or Console |
| 15 | Soft login (mobile / email) shows all saplings, without volunteer details | Done | /citizen-login; public API hides volunteer data |
| 16 | Citizen / volunteer can subscribe to an upcoming event | Done | /events, HR Event, HR Event Subscription |
| 17 | Volunteer sees adopted saplings and their details | Done | /my-trees, /volunteer |
| 18 | Map of planted / reported spots around GPS or chosen area (~1 sq km); moving the pin shows a different set | Done | /trees loads the visible map area; Near me |
| 19 | Dashboard: saplings planted (clickable), requests completed, volunteer hours, guards removed and installed | Done | /impact and Number Cards in the admin workspace |
| 20 | QR code on every location, scannable for details | Done | HR Site QR label, /spot-qr, /qr-view; QR scan tested on a phone |
| 21 | Public: tree type (clickable), date planted, volunteer, age. Volunteer / admin only: maintenance done, date-wise | Done | Tree type and age on the map panel; care history date-wise for signed-in volunteers and admins (this update) |
| 22 | Photo uploads optimised so storage stays cheap (S3 if available) | Done | Every photo shrunk on upload (this update). Pointing storage at S3 is a setup step: docs/PHOTO_STORAGE.md |
| 23 | Duplicate Report doctype: each duplicate with its near site and photo; admin deletes into Deleted Sites and can re-plant | Done | HR Duplicate Report, HR Deleted Site |
| 24 | Everything in Kanban view | Done | Boards for every status-based doctype, in Desk and the Console |

Done 22 of 24. In progress 2: points 5 and 6 depend on testing on real phones in the field, not on more code.

Setup needed on the live site: an outgoing Email Account (codes and confirmations); optional S3 storage (docs/PHOTO_STORAGE.md); Google keys are optional because the app falls back to OpenStreetMap.
