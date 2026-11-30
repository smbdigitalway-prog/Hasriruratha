# Hasiru Ratha: volunteers, assign dialog, Console changes

Unzip into the root of your repo (it merges into `hasiruratha/`). New files only, nothing of yours is overwritten:

- hasiruratha/hasiruratha/doctype/hr_volunteer_task/   (new doctype, created on migrate)
- hasiruratha/hasiruratha/page/hr_console/hr_volunteers.py   (nearby volunteers, assign, notify, volunteer API)
- hasiruratha/public/js/hr_console_ext.js   (Console changes)
- hasiruratha/www/my-tasks.html, my-tasks.py   (volunteer page: /my-tasks)

## ONE line to add in hasiruratha/hooks.py
    page_js = {"hr-console": "public/js/hr_console_ext.js"}
(if hooks.py already has page_js, add the "hr-console" entry to it)

Then push > Update app on Frappe Cloud > Migrate. Hard refresh the Console (Ctrl+Shift+R).

## What it does
- "Photo of the sapling" shows as "Photo of the spot" in the Console dialogs.
- Assign a volunteer: choose A tree report / A tree / A visit, pick it (photo, place), then tick volunteers, nearest first, with km.
  Several volunteers can be ticked. The first one is also saved the old way (assigned volunteer on the report / tree).
- Plan a visit: same volunteer list below "Volunteers needed"; ticked volunteers are assigned when the visit is saved.
- Volunteers are told by email (needs an Email Account in Frappe Cloud) and an in-app notification if they have a User with that email.
- Volunteer opens /my-tasks (login with the Gmail from the volunteer form): sees the task, place, map, the admin's photo and note,
  then taps Accepted / On the way / Done / Could not complete / Declined, adds a note and uploads a photo. Done needs a photo.
- Console has a new "Volunteer tasks" card: status, volunteer, distance, the volunteer's note and photo. The admin also gets a notification on each update.

## Distances
Measured from the volunteer's GPS if HR Volunteer has latitude/longitude fields (gps_lat/gps_lng, latitude/longitude, lat/lng),
otherwise from the centre of the volunteer's area (average of the sites in that area). Unknown = shown last.

## Needs on HR Volunteer
An email field (email, email_id, gmail, google_email, volunteer_email, user_email or user). Without it the volunteer cannot log into /my-tasks
and cannot be emailed (the list shows "no email: will not be notified").

## "Waiting for GPS" wording
That text is not in the files I have (hr_console.js / hr_console.py). Find it in the repo and change it to "No GPS (imported)":
    grep -rn "Waiting for GPS" hasiruratha/
