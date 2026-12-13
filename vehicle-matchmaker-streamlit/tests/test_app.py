"""End-to-end tests of the Streamlit app using Streamlit's built-in AppTest (no browser needed)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from streamlit.testing.v1 import AppTest  # noqa: E402

import images  # noqa: E402


@pytest.fixture(autouse=True)
def no_downloads(monkeypatch):
    """Keep tests fast and offline: pretend the network just failed."""
    monkeypatch.setattr(images, "try_download", lambda v: False)


def _app():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception
    return at


def _button(at, label):
    return next(b for b in at.button if b.label == label)


def test_home_page_loads():
    at = _app()
    assert any("Tell us what you need" in m.value for m in at.markdown)
    assert at.session_state["nav"] == "Home"


def test_finder_returns_results_and_buttons_work():
    at = _app()
    at.selectbox[0].set_value("SUV")                     # vehicle type
    at.multiselect[0].set_value(["Family trips"])        # usage
    at.multiselect[1].set_value(["High mileage"])        # priorities
    at.button[0].click().run()                           # the form's submit button
    assert not at.exception
    result = at.session_state["result"]
    assert result["matches"] and all(m["category"] == "SUV" for m in result["matches"])

    first = result["matches"][0]["id"]
    at.button(key=f"fav-res-{first}").click().run()
    at.button(key=f"cmp-res-{first}").click().run()
    assert first in at.session_state["favourites"] and first in at.session_state["compare"]


@pytest.mark.parametrize("page", ["Browse", "Compare", "Saved", "How it works", "About"])
def test_every_page_renders(page):
    at = _app()
    at.session_state["nav"] = page
    at.run()
    assert not at.exception


def test_compare_page_with_two_vehicles():
    at = _app()
    at.session_state["compare"] = ["maruti-swift", "tata-punch"]
    at.session_state["nav"] = "Compare"
    at.run()
    assert not at.exception
    assert any("cmp-table" in m.value for m in at.markdown)


def test_empty_result_message():
    at = _app()
    at.select_slider[0].set_value(10000)
    at.selectbox[0].set_value("Car")
    at.button[0].click().run()
    assert not at.exception
    assert at.session_state["result"]["matches"] == []
    assert any("No vehicle fits" in m.value for m in at.markdown)
