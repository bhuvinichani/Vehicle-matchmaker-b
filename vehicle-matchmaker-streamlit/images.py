"""
Vehicle photos for Vehicle Matchmaker.

Where the photos come from
--------------------------
Every vehicle in vehicle_data.py names one specific, freely licensed photo on
Wikimedia Commons (image=dict(file=..., caption=...)). We picked each file by checking its
title / description so that it shows the correct model. Vehicles without a verified photo
have image=None and get a clean placeholder instead - never a photo of another vehicle.

How a photo reaches the screen
------------------------------
1. If assets/vehicles/<id>.jpg exists, it is used (works offline).
2. Otherwise the app downloads the photo ONCE from Wikimedia Commons, crops it to a
   16:10 card shape, saves it to assets/vehicles/<id>.jpg and records the author and licence
   in assets/vehicles/credits.json. (You can also run:  python scripts/download_images.py)
3. If there is no internet, the placeholder is shown and the app keeps working.
"""
import io
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
IMAGE_DIR = BASE_DIR / "assets" / "vehicles"
CREDITS_FILE = IMAGE_DIR / "credits.json"

COMMONS_API = os.environ.get("VM_COMMONS_API", "https://commons.wikimedia.org/w/api.php")
COMMONS_FILE_PAGE = "https://commons.wikimedia.org/wiki/File:"
USER_AGENT = "VehicleMatchmaker/2.0 (student college project; Python urllib)"
CARD_SIZE = (960, 600)          # 16:10
TIMEOUT_SECONDS = 8
RETRY_AFTER_SECONDS = 600       # after a network failure, wait 10 minutes before trying again

_lock = threading.Lock()
_last_network_failure = 0.0


# ----------------------------------------------------------------------------- credits
def commons_page_url(file_name):
    return COMMONS_FILE_PAGE + urllib.parse.quote(file_name.replace(" ", "_"), safe="(),'_-.!\"")


def load_credits():
    try:
        return json.loads(CREDITS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_credit(vehicle_id, credit):
    with _lock:
        data = load_credits()
        data[vehicle_id] = credit
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        CREDITS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def credit_for(v):
    """Attribution info for a vehicle photo (works even before the photo is downloaded)."""
    if not v.get("image"):
        return None
    saved = load_credits().get(v["id"], {})
    return dict(
        caption=v["image"]["caption"],
        page_url=saved.get("page_url") or commons_page_url(v["image"]["file"]),
        artist=saved.get("artist"),
        license=saved.get("license"),
    )


# ----------------------------------------------------------------------------- downloading
def _http_get(url, timeout=TIMEOUT_SECONDS):
    url = urllib.parse.quote(url, safe=":/?=&%#;,+()'!~*@$")  # encode stray spaces, keep existing %XX
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _strip_html(text):
    import re
    return re.sub(r"<[^>]+>", "", text or "").strip()


def fetch_commons_image(file_name):
    """Ask the Commons API for a 960-px thumbnail + licence info, then download it."""
    query = urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": "File:" + file_name.replace("_", " "),
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": CARD_SIZE[0],
    })
    info = json.loads(_http_get(f"{COMMONS_API}?{query}"))
    page = next(iter(info["query"]["pages"].values()))
    if "imageinfo" not in page:
        raise FileNotFoundError(f"Commons has no file named {file_name!r}")
    ii = page["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    credit = dict(
        file=file_name,
        page_url=ii.get("descriptionurl") or commons_page_url(file_name),
        artist=_strip_html(meta.get("Artist", {}).get("value")) or None,
        license=_strip_html(meta.get("LicenseShortName", {}).get("value")) or None,
    )
    return _http_get(ii.get("thumburl") or ii["url"]), credit


def to_card_jpeg(raw_bytes):
    """Crop any photo to a 16:10 card and return JPEG bytes."""
    img = Image.open(io.BytesIO(raw_bytes))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (14, 15, 19))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    img = img.convert("RGB")
    target = CARD_SIZE[0] / CARD_SIZE[1]
    w, h = img.size
    if w / h > target:                      # too wide -> trim the sides
        new_w = int(h * target)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:                                   # too tall -> trim top/bottom (keep a bit more of the bottom)
        new_h = int(w / target)
        top = int((h - new_h) * 0.55)
        img = img.crop((0, top, w, top + new_h))
    img = img.resize(CARD_SIZE, Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return out.getvalue()


def local_image_path(v):
    path = IMAGE_DIR / f"{v['id']}.jpg"
    return path if path.exists() else None


def download_vehicle_image(v, force=False):
    """Download one vehicle photo. Returns True if a photo is now available locally."""
    if not v.get("image"):
        return False
    path = IMAGE_DIR / f"{v['id']}.jpg"
    if path.exists() and not force:
        return True
    raw, credit = fetch_commons_image(v["image"]["file"])
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(to_card_jpeg(raw))
    tmp.replace(path)
    credit["caption"] = v["image"]["caption"]
    _save_credit(v["id"], credit)
    return True


def try_download(v):
    """Like download_vehicle_image but never raises; pauses after a network failure."""
    global _last_network_failure
    if time.time() - _last_network_failure < RETRY_AFTER_SECONDS:
        return False
    try:
        return download_vehicle_image(v)
    except Exception:  # offline, blocked, file renamed on Commons ... -> placeholder
        _last_network_failure = time.time()
        return False


# ----------------------------------------------------------------------------- placeholder
def _font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", "arialbd.ttf" if bold else "arial.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


_placeholder_cache = {}


def placeholder_image(v):
    """A clean, clearly-labelled placeholder (never a photo of a different vehicle)."""
    pending = bool(v.get("image"))  # a verified photo exists but has not been downloaded yet
    key = (v["id"], pending)
    if key in _placeholder_cache:
        return _placeholder_cache[key]
    w, h = CARD_SIZE
    img = Image.new("RGB", (w, h), (17, 19, 24))
    d = ImageDraw.Draw(img)
    for y in range(h):  # soft vertical gradient
        shade = int(17 + 14 * (1 - y / h))
        d.line([(0, y), (w, y)], fill=(shade, shade + 2, shade + 7))
    d.ellipse([w * 0.18, h * 0.62, w * 0.82, h * 0.86], fill=(36, 24, 20))
    d.rectangle([60, 70, 160, 76], fill=(255, 90, 31))
    d.text((60, 96), v["make"].upper(), font=_font(30, bold=True), fill=(255, 140, 80))
    d.text((60, 140), v["model"], font=_font(54, bold=True), fill=(243, 239, 232))
    d.text((60, 220), v["category"], font=_font(30), fill=(154, 149, 140))
    note = "Photo downloads automatically when online" if pending else "Verified photo not available"
    d.text((60, h - 90), note, font=_font(26), fill=(154, 149, 140))
    _placeholder_cache[key] = img
    return img


def get_image(v, allow_download=True):
    """Return (image_for_st_image, is_real_photo)."""
    path = local_image_path(v)
    if path is None and allow_download and v.get("image"):
        if try_download(v):
            path = local_image_path(v)
    if path is not None:
        return str(path), True
    return placeholder_image(v), False
