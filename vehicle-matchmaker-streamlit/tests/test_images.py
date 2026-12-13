"""Tests for the photo pipeline. A tiny local web server pretends to be Wikimedia Commons,
so these tests run offline and never touch the real assets/vehicles folder."""
import io
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import images  # noqa: E402
from vehicle_data import VEHICLES  # noqa: E402


def _jpeg(w, h):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (200, 30, 30)).save(buf, "JPEG")
    return buf.getvalue()


class _FakeCommons(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        port = self.server.server_address[1]
        if self.path.startswith("/api"):
            body = json.dumps({"query": {"pages": {"1": {"imageinfo": [{
                "thumburl": f"http://127.0.0.1:{port}/img.jpg", "url": "unused",
                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Test.jpg",
                "extmetadata": {"Artist": {"value": "<a href='x'>Test Author</a>"},
                                "LicenseShortName": {"value": "CC BY-SA 4.0"}}}]}}}}).encode()
            ctype = "application/json"
        else:
            body, ctype = _jpeg(1200, 900), "image/jpeg"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_every_photo_reference_is_well_formed():
    for v in VEHICLES:
        if v["image"]:
            assert v["image"]["file"] and v["image"]["caption"], v["id"]
            assert images.commons_page_url(v["image"]["file"]).startswith("https://commons.wikimedia.org/wiki/File:")


def test_crop_to_card_shape():
    for size in [(1200, 900), (800, 1600), (4000, 1000)]:
        out = Image.open(io.BytesIO(images.to_card_jpeg(_jpeg(*size))))
        assert out.size == images.CARD_SIZE


def test_placeholder_for_vehicle_without_photo():
    v = next(v for v in VEHICLES if not v["image"])
    img, real = images.get_image(v, allow_download=False)
    assert real is False and img.size == images.CARD_SIZE


def test_download_with_fake_commons(tmp_path, monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), _FakeCommons)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(images, "COMMONS_API", f"http://127.0.0.1:{server.server_address[1]}/api")
        monkeypatch.setattr(images, "IMAGE_DIR", tmp_path)
        monkeypatch.setattr(images, "CREDITS_FILE", tmp_path / "credits.json")
        monkeypatch.setattr(images, "_last_network_failure", 0.0)
        v = next(v for v in VEHICLES if v["image"])
        path, real = images.get_image(v)
        assert real and Path(path).exists()
        assert Image.open(path).size == images.CARD_SIZE
        credit = images.credit_for(v)
        assert credit["artist"] == "Test Author" and credit["license"] == "CC BY-SA 4.0"
    finally:
        server.shutdown()


def test_offline_falls_back_to_placeholder(tmp_path, monkeypatch):
    monkeypatch.setattr(images, "COMMONS_API", "http://127.0.0.1:9/api")   # nothing listens on port 9
    monkeypatch.setattr(images, "IMAGE_DIR", tmp_path)
    monkeypatch.setattr(images, "_last_network_failure", 0.0)
    v = next(v for v in VEHICLES if v["image"])
    img, real = images.get_image(v)
    assert real is False and img.size == images.CARD_SIZE
