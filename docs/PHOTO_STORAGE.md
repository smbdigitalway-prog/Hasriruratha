# Photo storage (requirement 22)

## What the app does by itself
Every image saved as a Frappe `File` (planting, report, care log, visit and task photos) is shrunk once, right after it is saved
(`hasiruratha/photos.py`, hooked in `hooks.py` as `File.after_insert`):

* long side limited to 1600 px, JPEG / WebP quality 80, EXIF rotation applied and metadata dropped
* files under 250 KB are left alone, photos are never enlarged, and a file that would not get smaller is kept as it was
* any error is written to the Error Log and the original upload stays untouched

In a local test a 10.9 MB 4000x3000 JPEG became about 0.6 MB. Real phone photos usually end up at 200 to 400 KB.
Test it yourself: `python tools/test_photo_shrink.py`

## Putting the files on S3 (optional, a setup step on your side)
This cannot be done from code in this repo, because it depends on your hosting plan:

1. Create an S3 bucket (or any S3-compatible store) and an access key limited to that bucket.
2. Frappe Cloud: check the dashboard for an offsite / S3 storage option for your plan, or install a Frappe S3 attachment app and add the bucket keys in its settings.
3. After it is on, upload one photo from `/plant` and confirm the file URL points at the bucket.

The shrink step runs on the local disk copy. If you later move to an S3 app that stores the upload before this hook runs, the files will still be as big as the phone sent them. In that case also limit the size in the browser (the volunteer task page already resizes photos before sending).
