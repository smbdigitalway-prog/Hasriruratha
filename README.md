# Hasiru Ratha (Frappe app)

A tree-planting and tree-care system for Bengaluru, built on the Frappe framework.
Citizens plant and report trees, volunteers look after them, and the admin team runs everything from the Frappe Desk.

* Live site: `hasiruratha.nvi.frappe.cloud`
* Needs Frappe v15 or v16 (see `pyproject.toml`)

---

## 1. Who uses it, and where

| | Citizen | Volunteer | Admin |
|---|---|---|---|
| **Who** | Anyone who plants or reports a tree | Approved helpers who care for trees | Hasiru Ratha core team |
| **Works in** | Website pages (no Desk) | Website pages (no Desk) | Frappe Desk |
| **Role** | `HR Citizen` (website only) | `HR Volunteer` (website only, no Desk) | `HR Admin` (or System Manager) |
| **Sign in** | `/citizen-login`: your **name** and a **mobile number or email**. No code. Visitors sign in first, then see the site | `/volunteer-login`: type your **mobile number or email**, get a **6-digit code** at the email you joined with. First time: `/volunteer-signup` (email code, volunteer ID is given, an admin approves). A password is optional | Normal Frappe login. Admins can never sign in through the citizen or volunteer pages |
| **Can do** | Plant a tree, report a tree, raise a request, follow its status, browse the public map, subscribe to events | See and care for their own trees, log care, accept and finish tasks, write Green Diary entries | Review everything, assign volunteers, plan visits, merge or delete duplicates, see dashboards |

**Sign in first.** Every visitor lands on `/citizen-login`, types a name and a mobile number or email, and then sees the site. The one-time code is only for volunteers. To open the website to everyone again, tick *Let visitors browse without signing in* in **Hasiruratha Settings**.

**Photos are shrunk on upload** (long side 1600 px, quality 80), so storage stays small. See `docs/PHOTO_STORAGE.md`.

**Safety of the no-code sign-in:** it can only open a plain citizen account, never an admin and never a volunteer. Anyone typing someone else's number gets that person's citizen account, so the citizen pages never show phone numbers or emails.

**Home page numbers are live.** *Trees on our map, Trees cared for in the last 12 months, Waterings logged this year, Active volunteers* come straight from the records. A new tree, care log or volunteer updates them at once, and a page that is already open refreshes them every 30 seconds.

### Citizen pages
| Page | What it is |
|---|---|
| `/hasiru-ratha` | The public home page (a Frappe Web Page made of "HR Block ..." sections) |
| `/trees` | Map of every planting spot. No volunteer details are shown |
| `/all-trees` | **Every tree in a list**, for any signed-in person: how many trees there are, how many are looked after, filters by zone, a *Details* panel on every tree (photo, GPS with a map and directions link, status, who looks after it, open problems, recent care), a *Report a problem* button, and *Volunteer for it* on trees with no caretaker. A volunteer can **log care** (activity, hours, photo) on a tree they look after and it goes straight to the admin. Citizens see only whether a tree has a caretaker |
| `/plant`, `/report` | Guided "plant a tree" and "report a tree" flows (photo, location, a few questions) |
| `/plant-a-tree/new`, `/report-a-tree/new` | The same actions as Frappe Web Forms |
| `/request`, `/my-requests` | Raise a "new location" or "maintenance" request and follow it |
| `/my-reports`, `/my-trees`, `/my-status` | The citizen's own reports, trees and progress |
| `/events`, `/green-diary`, `/internship` | Events to subscribe to, the Green Diary, internship applications |

### Volunteer pages
| Page | What it is |
|---|---|
| `/volunteer` | **My volunteer record**, on the website: the trees I look after, the trees and visits I asked for (with Pending / Approved), the trees I planted, the problems I reported, and the tasks from the admin, in the same style as My reports and My plantings. On the home page the *Become a Volunteer* card turns into *My volunteer record* once signed in. Volunteers land here after signing in. To find more work they open **All trees** (`/all-trees`): every tree in every zone, who looks after it, a *Report a problem* button on each, **I can look after this**, and a *Who is doing what* feed (first names only). **I am available** is on upcoming visits. The map stays on `/trees`. The admin accepts the request in one click (an *HR Application*), and an accepted visit becomes a task. For tasks they update the status and upload a photo as proof (`/my-tasks`). They have **no access to the Desk** |
| `/volunteer-signup`, `/volunteer-login`, `/volunteer-reset` | Join (name, mobile, email, address, road, area, pin code, zone, what to help with, free on weekdays / Saturdays / Sundays, email code, password), sign in, set or reset the password. The volunteer gets a **volunteer ID** when they join; an admin approves. The old `/become-a-volunteer` form is retired and redirects here |
| `/trees` | The map, plus the volunteer's own trees (*My volunteer trees* in the menu and on the *See my trees* button after sign-up). Trees assigned to the volunteer; log watering and other care, add GPS |
| `/my-tasks` | Tasks the admin assigned: accept, on the way, done (photo needed), declined |
| `/green-diary-new`, `/gps-tagging`, `/impact` | Add a diary entry, tag GPS on imported trees, see the impact numbers, including how many volunteers are active |
| Desk | Not available to volunteers. Everything they need is on the website pages above |

### Admin (Desk)
| Where | What it is |
|---|---|
| **How many volunteers?** | The *Active Volunteers* and *Volunteer Applications Pending* number cards on the workspace, or the HR Volunteer list (the count is at the top right) |
| Workspace **Hasiru Ratha Admin** (`/desk/hasiruratha/hasiru_ratha_admin`) | Home for the team: shortcuts, Number Cards, charts. It is built by hand on the site, not shipped in this repo |
| **Console** (`/app/hr-console`) | Plant a sapling, report a tree, plan a visit, assign volunteers, review duplicates, see citizen submissions and volunteer tasks. Every action needs a photo and a place on the map |
| **Kanban boards** | One board per status-based DocType (reports, requests, applications, visits ...) |
| **Number Cards and charts** | Trees planted, open reports, pending volunteer applications, volunteer hours ... |
| **Approve / Reject** | On the *HR Application* form (volunteer applications, tree requests, visit requests) |


## QR codes: open, update status, verify

Every record that has a status has one QR code (Desk form -> Actions -> **QR code**, then Print label). The QR holds only a link
(`/qr-view?doctype=...&name=...`), so it **never changes**: the page behind it always shows the live status.

| Who scans | What they can do |
|---|---|
| Citizen (signed in) | Sees **only the things they made**: their own tree (tree ID, species, status), planting request, report or request, with photo and a progress bar. Read only. **Never** sees visits, tasks, care logs, volunteers or spots. A QR for someone else's record shows "belongs to someone else" |
| Visitor (not signed in) | A tree's QR shows the short summary the public map already shows. Any other QR sends them to `/citizen-login` first, then back to the page |
| Volunteer (signed in) | On **their own** task / tree report / visit: update status, add a photo and note. Tasks: set *Done* (photo needed). Tree reports and visits: **I finished this** (photo needed) |
| Admin | Change any status, or answer **Yes, it's done** / **Not done yet** when a volunteer has finished. *Yes* sets Resolved / Completed / verified; *Not done yet* sends it back and tells the volunteer |

**Where a citizen finds their QR codes:** every card on *My trees* (`/my-trees`), *My reports* (`/my-reports`), *My requests*
(`/my-requests`) and *My status* (`/my-status`) shows a QR with the record's ID and **Open / Print QR** links. A planting request that has
become a tree shows the **tree's** QR and tree ID. Citizens can print the label (`/record-qr`) of their own records only.
Visits, tasks, care logs, volunteers and spots (HR Visit, HR Volunteer Task, HR Care Log, HR Volunteer, HR Site) are signed-in volunteer / admin only.

Records covered: HR Volunteer Task, HR Tree Report, HR Visit (volunteer + admin verify); HR Tree, HR Site, HR Citizen Planting, HR Request,
HR Citizen Report (admin sets status); HR Volunteer and HR Care Log (QR opens the record, no status). Run `bench migrate` after updating
(new fields: verified / verified by / verified on, work done, proof photo). Tests: `tools/test_qr_status.py`, `tools/test_citizen_qr.py`.

---

## 2. Site, tree and zone: what is what

| | Holds | Example |
|---|---|---|
| **HR Zone** | A part of the city. Has many areas | Jayanagar, JP Nagar, Electronic City |
| **HR Area / HR Road** | Names of places, each inside a zone | Jayanagar 3rd Block, Reddy Mane Road |
| **HR Site** | The **place**: a *spot* (one place) or a *stretch* (a road length), with GPS, area, road, zone and photo | S-BLR-087, Avarekayi signal |
| **HR Tree** | The **tree itself** at a site: tree ID, species, sapling or planting type, condition, caretaker | T-0412, Neem, sapling |

One site can hold many trees. Open a site to see its trees; open a tree to see which site it stands on.

**Zones grow by themselves.** When a citizen plants from a place that no zone covers (for example Electronic City), the app finds the locality from the GPS, makes a new zone with that name, and files the areas and roads typed there under it. The same happens when a volunteer picks *My zone is not listed* at sign-up (after the email is confirmed). It works only inside the Bengaluru region, makes at most 5 new zones a day, and marks the zone *made automatically* so an admin can rename or merge it. See `hasiruratha/zones.py`.

---

## 3. How the pieces fit together

```
Citizen / volunteer                  Saved first (the admin's inbox)           Processed into the real records
-------------------                  -------------------------------           -------------------------------
/plant, /plant-a-tree      ---->     HR Citizen Planting          ---->        HR Site + HR Tree
/report, /report-a-tree    ---->     HR Citizen Report            ---->        HR Tree Report
/volunteer-signup          ---->     (email code, then saved)     ---->        HR Volunteer (volunteer ID) + HR Application
/request                   ---->     HR Request                   (admin decides)

Admin (Desk / Console)  ->  assigns volunteers (HR Volunteer Task), plans HR Visit, resolves reports,
                            decides duplicates (HR Duplicate Report -> keep / merge / delete -> HR Deleted Site)
```
The "saved first, processed after" step lives in `hasiruratha/citizen_forms.py` and `citizen_api.py`.
The status goes back to the citizen automatically, so `/my-status` and `/my-reports` stay current.

**Duplicate protection:** a new site within 25 m of an existing one (or on the same road and area within 150 m) is set to *Needs Review*. An admin then keeps it, merges it, deletes it, or re-plants it.

---

## 4. Where the data lives (DocTypes)

28 DocTypes, all in the module **Hasiruratha** (`hasiruratha/hasiruratha/doctype/`). Full table: [`docs/DOCTYPES.md`](docs/DOCTYPES.md).

| Group | DocTypes |
|---|---|
| **Places** | HR Zone, HR Area, HR Road, HR Landmark, HR Route, HR Site (spot or stretch), HR Tree, HR Species |
| **Care of trees** | HR Tree Report, HR Visit, HR Care Log, HR Condition |
| **Volunteers** | HR Volunteer, HR Application, HR Volunteer Task |
| **Citizen submissions** | HR Citizen Planting, HR Citizen Report, HR Request |
| **Duplicates** | HR Duplicate Report, HR Deleted Site |
| **Community and website** | HR Event, HR Event Subscription, HR Diary Entry, HR Internship Application, HR Milestone, HR Gallery Image, Hasiruratha Settings |
| **Sign-in support** | HR Device Login ("keep me signed in" on a phone) |

---

## 5. Repository map

```
hasiruratha/                       <- the Frappe app package
  hooks.py, modules.txt            app wiring (roles, doc events, website include, jinja helpers)
  hasiruratha/                     the module
    doctype/                       the 28 DocTypes (json + python + js)
    page/hr_console/               the admin Console (hr_console.py/js) and volunteer tasks (hr_volunteers.py)
    web_form/                      plant-a-tree, report-a-tree
    web_template/                  HR Navbar, Hero, Impact, Footer ... (website building blocks)
    number_card/, dashboard*/      Desk number cards and charts
  www/                             website pages (/trees, /request, /my-tasks, /volunteer-login ...)
  templates/                       page templates and includes used by www/
  website_content/                 source of the "HR Block ..." sections and the map scripts
  public/                          css, js, and the site photos
  patches/ + patches.txt           one-time upgrades that run on migrate
  api.py, citizen_api.py, citizen_forms.py, request_api.py, care_api.py,
  event_api.py, stats_api.py, public_api.py, boards.py     backend (what the pages call)
  citizen_auth.py, volunteer_auth.py, otp.py                sign-in and email codes
  zones.py                                                  makes a new zone for a new place
  tree_hub.py, volunteer_home.py                            the tree directory, and the volunteer's tree and visit requests
  permissions.py, install.py, renderer.py                   roles, first-time setup, redirects
docs/                              notes, setup guide, requirements status, doctype list, archive/
tools/                             test scripts (not part of the running app)
```

---

## 6. Install and deploy

**Frappe Cloud**
1. Push this repo to GitHub (the root must contain `pyproject.toml` and the `hasiruratha/` folder).
2. Frappe Cloud: add the app from GitHub, deploy, then **Update app**.
3. Run **Migrate**. This creates the roles, DocTypes, Web Forms, runs new patches, and copies the home page blocks in `website_content/blocks/` into the site every time (so edit those files, not the blocks in the Desk, or Migrate will overwrite your Desk edits).
4. Add an outgoing **Email Account** (Settings, Email Account). Citizen and volunteer codes cannot be sent without it. If a person says no code arrives, this is the first thing to check (Email Account list: one account with *Enable Outgoing* and *Default Outgoing* ticked), then the Email Queue and Error Log lists.
5. Open **Hasiruratha Settings**. The Google keys are optional; without them the app uses OpenStreetMap.
6. Give your admin users the role **HR Admin**.

**Local bench**
```
bench get-app https://github.com/smbdigitalway-prog/Hasriruratha
bench new-site hasiruratha.localhost --install-app hasiruratha
bench --site hasiruratha.localhost execute hasiruratha.install.make_demo_data   # optional sample data
bench start     # then open http://hasiruratha.localhost:8000/trees
```
Phone GPS only works over HTTPS (or localhost).

**Home page "Log in" buttons:** the block "HR Block Login" on the Web Page takes its links from *Edit Values*. Set *Log in link* to `/citizen-login` and *Sign up link* to `/volunteer-signup` so visitors never land on Frappe's own `/login`.

---

## 7. Documents and tests

| File | What is in it |
|---|---|
| [`docs/FRAPPE_SETUP.md`](docs/FRAPPE_SETUP.md) | Setup steps on the site: Web Forms, roles, Email Account |
| [`docs/DOCTYPES.md`](docs/DOCTYPES.md) | Every DocType: what it stores, who fills it, where it is used |
| [`docs/REQUIREMENTS_STATUS.md`](docs/REQUIREMENTS_STATUS.md) | The 22 requirements from the review meetings, plus the 2 extra asks, and their status |
| [`docs/PHOTO_STORAGE.md`](docs/PHOTO_STORAGE.md) | How photos are shrunk on upload, and how to put files on S3 |
| [`docs/PROJECT_NOTES.md`](docs/PROJECT_NOTES.md) | Design decisions and the dated changelog |
| `docs/archive/` | Older install and change notes, kept for history |
| `tools/` | `smoke_test.py` (needs a running dev server), `test_photo_shrink.py` (photo shrinker, needs only Pillow), `test_console_evidence.py` (run in `bench console`), flow tests, and `e2e/` phone-size browser tests |
