"""
Download every vehicle photo once, so the project works fully offline and the photos can be
committed to GitHub.

Run from the project folder:
    python scripts/download_images.py

What it does: for each vehicle in vehicle_data.py that has a verified Wikimedia Commons photo,
it saves a 960x600 JPEG to assets/vehicles/<id>.jpg and writes the author + licence to
assets/vehicles/credits.json. Photos that already exist are skipped. It also writes
assets/vehicles/PHOTO_CREDITS.md (a human-readable attribution list).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import images  # noqa: E402
from vehicle_data import VEHICLES  # noqa: E402


def write_credits_markdown():
    credits = images.load_credits()
    lines = ["# Photo credits", "",
             "All vehicle photos come from Wikimedia Commons. Each is used under the licence shown; "
             "follow the link for full details.", "",
             "| Vehicle | Photo | Author | Licence |", "|---|---|---|---|"]
    for v in VEHICLES:
        if not v.get("image"):
            continue
        c = credits.get(v["id"], {})
        url = c.get("page_url") or images.commons_page_url(v["image"]["file"])
        lines.append(f"| {v['make']} {v['model']} | [{v['image']['caption']}]({url}) | "
                     f"{c.get('artist') or 'see link'} | {c.get('license') or 'see link'} |")
    (images.IMAGE_DIR / "PHOTO_CREDITS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ok, failed = 0, []
    for v in VEHICLES:
        if not v.get("image"):
            continue
        if images.local_image_path(v):
            ok += 1
            continue
        try:
            images.download_vehicle_image(v)
            ok += 1
            print(f"  downloaded  {v['id']}")
            time.sleep(0.5)  # be polite to Wikimedia's servers
        except Exception as exc:  # noqa: BLE001
            failed.append(v["id"])
            print(f"  FAILED      {v['id']}: {exc}")
    write_credits_markdown()
    print(f"\n{ok} photo(s) ready in {images.IMAGE_DIR}")
    if failed:
        print(f"{len(failed)} failed (check your internet connection and run again): {', '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
