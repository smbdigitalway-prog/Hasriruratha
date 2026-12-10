"""Standalone check of the photo shrinker (needs only Pillow). Run from the repo root: python tools/test_photo_shrink.py"""
import importlib.util, io, sys, types
sys.modules.setdefault("frappe", types.ModuleType("frappe"))
spec = importlib.util.spec_from_file_location("photos", "hasiruratha/photos.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from PIL import Image

big = Image.effect_noise((4000, 3000), 60).convert("RGB")
b = io.BytesIO(); big.save(b, "JPEG", quality=95); data = b.getvalue()
new, changed = m.shrink_bytes(data, ".jpg")
w, h = Image.open(io.BytesIO(new)).size
assert changed and len(new) < len(data) and max(w, h) <= m.MAX_SIDE, "big photo was not shrunk"
print("OK  %d KB -> %d KB (%dx%d)" % (len(data) // 1024, len(new) // 1024, w, h))
