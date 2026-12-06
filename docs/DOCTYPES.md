# DocTypes

All 29 live in the module **Hasiruratha**: `hasiruratha/hasiruratha/doctype/<name>/`. Each folder has the `.json` (fields), the `.py` (rules) and sometimes `.js` (buttons, list view).

Every DocType below is referenced by the running code; none is an unused leftover.

| Group | DocType | What it stores | Who creates it | Where it is used |
|---|---|---|---|---|
| Places | HR Zone | A zone of the city (id, name, coordinator, public description). New places get a zone made automatically (`zones.py`) | Admin, or automatically | Zone filters, citizen map, dashboards |
| Places | HR Area | A neighbourhood inside a zone. New typed names start as *Unverified* until merged | Admin; created when someone types a new area | Dropdown everywhere an address is asked |
| Places | HR Road | A road, linked to a zone | Admin; auto-added from typed names | Addresses, filters |
| Places | HR Landmark | A landmark near a site, with GPS | Admin | HR Site, HR Request |
| Places | HR Route | A watering route (a named group of spots) | Admin; watering sheet import | HR Site, HR Care Log |
| Places | HR Site | A planting spot or a stretch of trees: place, photo, GPS, status, possible duplicate | Citizen planting, admin, volunteer | Public map, Console, QR labels, Kanban |
| Places | HR Tree | One tree at a site: species, planting type, condition, status, caretaker volunteer | Citizen planting, admin | Map, My trees, volunteers' Desk |
| Places | HR Species | Tree types: common, Kannada and botanical name, photo, care notes | Admin | HR Tree, public map popups |
| Care of trees | HR Tree Report | A problem report on a tree (issue type, priority, status, assigned volunteer) | Citizen report, admin | Console, Kanban, My reports |
| Care of trees | HR Visit | A planned or completed visit to a site with the service type | Admin (Plan a visit) | Console, volunteers |
| Care of trees | HR Care Log | One care action on a tree: watering, guard installed or removed, pruning, hours, photo | Volunteers, admin, sheet import | My trees, impact numbers |
| Care of trees | HR Condition | Condition note on a tree, site or visit (resolved or not, watering needed). Carried over from the old Sheet | Admin, API | HR Site form |
| Volunteers | HR Volunteer | The volunteer: **volunteer ID**, name, mobile, email, address, road, area, zone, interests, availability (weekday mornings, weekend mornings, weekday evenings, Saturdays, Sundays, flexible), active or not | Created when an application is approved, or by admin | Assignments, sign-in, impact hours |
| Volunteers | HR Volunteer Request | **Retired.** Only the old `/become-a-volunteer` web form saved here. That form is unpublished and redirects to `/volunteer-signup`, which writes straight to HR Volunteer and HR Application. The DocType stays, empty, because older code (boards, number card, `citizen_forms.py`) still points at it; it can be removed once those references are cleaned up | Nobody now | Nothing new |
| Volunteers | HR Application | The approval record. Type **Volunteer Application** (someone asks to join) or **Admin Assignment** (admin gives a volunteer a tree). Status Pending, Approved, Rejected, Assigned, Cancelled, Completed | Created from a volunteer request, or by the admin | Also *Visit Request* (a volunteer offers to join a visit; accepting it makes a task) and tree requests from `/volunteer`. Accept / Reject buttons, Console, Kanban, ToDo for admins. **In use. Do not delete** |
| Volunteers | HR Volunteer Task | A task for a volunteer (plant, visit, report follow-up): place, date, distance, status, the volunteer's note and photo | Admin (Assign a volunteer) | `/my-tasks`, Console card *Volunteer tasks* |
| Citizen submissions | HR Citizen Planting | What the plant form saves first (photo, GPS, spot or stretch, number of trees) | Citizen | Admin review, then turned into HR Site and HR Tree |
| Citizen submissions | HR Citizen Report | What the report form saves first (photo, issue, GPS, chosen tree) | Citizen | Admin review, then turned into HR Tree Report |
| Citizen submissions | HR Request | A citizen request: *New location* or *Maintenance*, with GPS accuracy, address and photo | Citizen on `/request` | `/my-requests`, Console, Kanban |
| Duplicates | HR Duplicate Report | One row per flagged duplicate: the site, the one it is near, distance, both photos, decision | Created automatically for sites needing review | Console, Kanban |
| Duplicates | HR Deleted Site | A copy of every deleted site so it can be re-planted with the same id and photo | Created automatically on delete | Restore action |
| Community and website | HR Event | An upcoming event: date, time, zone, place | Admin | `/events` |
| Community and website | HR Event Subscription | Someone who subscribed to an event | Citizen or volunteer | Event page, confirmation email |
| Community and website | HR Diary Entry | A Green Diary story with photos. Admin approves before it is public | Volunteer | `/green-diary` |
| Community and website | HR Internship Application | An internship application (spam trap, rate limited, consent) | Visitor on `/internship` | Admin inbox |
| Community and website | HR Milestone | A year and a title for the About timeline. A child table of Hasiruratha Settings | Admin | Home page About section |
| Community and website | HR Gallery Image | A photo with caption and year. A child table of Hasiruratha Settings | Admin | Home page gallery |
| Community and website | Hasiruratha Settings | Single settings page: optional Google keys, About text, social links, contact email | Admin | Whole app |
| Sign-in support | HR Device Login | A "keep me signed in" token for a citizen's phone. Delete a row to sign that phone out | Created at citizen sign-in | `citizen_auth.py` |

## Two generations of citizen input
`HR Request` (page `/request`) is the first generation; `HR Citizen Planting` and `HR Citizen Report` (guided `/plant` and `/report`, and the Web Forms) are the second. Both are live, so the admin can see submissions from either.

## Names of the records
Places and people keep readable ids (`zone_id`, `site_id`, `tree_id`, `volunteer_id`, `report_id`, `visit_id`). Submissions use numbered names such as `HRCP-00012` (planting), `HRCR-` (report), `HRQ-` (request), `HRVR-` (volunteer request), `HRVT-` (volunteer task), `HRDR-` (duplicate report), `HRDS-` (deleted site), `EVT-` and `EVS-` (events).
