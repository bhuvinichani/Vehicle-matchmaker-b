"""
ui.py - reusable Streamlit UI pieces for Vehicle Matchmaker:
  * load_css()              - injects assets/style.css
  * session helpers         - favourites (saved) and comparison lists
  * vehicle_card()          - one photo card with Details / Save / Compare buttons
  * show_details()          - pop-up dialog with full specifications and the 3D model
  * card_grid()             - lays cards out 3 per row (Streamlit stacks them on phones)
"""
from html import escape
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import images
from matcher import (PRICE_STATUS_TEXT, VEHICLES_BY_ID, WEIGHTS, display_name, has_automatic,
                     price_text, spec_rows)
from viewer import results_html, viewer_payload

MAX_COMPARE = 3
CSS_FILE = Path(__file__).resolve().parent / "assets" / "style.css"


# ----------------------------------------------------------------------------- page setup
def load_css():
    css = CSS_FILE.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def init_state():
    defaults = dict(nav="Home", favourites=[], compare=[], result=None, sort="Best match")
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def embed_html(html, height):
    """Show a self-contained HTML page (used for the Three.js viewers).
    Newer Streamlit versions use st.iframe; older ones use components.html (now deprecated)."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height)


def single_choice(label, options, key, **kwargs):
    """A segmented control that always keeps one option selected.
    Newer Streamlit has required=True; on older versions we restore the last choice ourselves."""
    import inspect
    last_key = f"_{key}_last"
    st.session_state.setdefault(last_key, st.session_state.get(key) or options[0])
    if st.session_state.get(key) is None:  # user clicked the active option again
        st.session_state[key] = st.session_state[last_key]
    if "required" in inspect.signature(st.segmented_control).parameters:
        kwargs["required"] = True
    value = st.segmented_control(label, options, key=key, **kwargs) or st.session_state[last_key]
    st.session_state[last_key] = value
    return value


def go_to(page):
    """Callback for buttons that switch page."""
    st.session_state["nav"] = page


# ----------------------------------------------------------------------------- saved / compare
def toggle_favourite(vid):
    favs = st.session_state["favourites"]
    if vid in favs:
        favs.remove(vid)
        st.toast("Removed from saved vehicles")
    else:
        favs.append(vid)
        st.toast("Saved ♥ — see the 'Saved' tab")


def toggle_compare(vid):
    cmp = st.session_state["compare"]
    if vid in cmp:
        cmp.remove(vid)
    elif len(cmp) >= MAX_COMPARE:
        st.toast(f"You can compare up to {MAX_COMPARE} vehicles. Remove one first.")
    else:
        cmp.append(vid)
        st.toast(f"Added to comparison ({len(cmp)}/{MAX_COMPARE})")


def match_for(vid):
    """The latest recommendation result for a vehicle (score + reasons), if any."""
    result = st.session_state.get("result")
    if not result:
        return None
    for r in result["matches"] + result["alternatives"]:
        if r["id"] == vid:
            return r
    return None


# ----------------------------------------------------------------------------- small HTML pieces
def chip(text, kind=""):
    return f'<span class="chip {kind}">{escape(text)}</span>'


def credit_html(v, real_photo):
    if not real_photo and not v.get("image"):
        return '<div class="credit">No verified photo of this exact model yet — placeholder shown.</div>'
    c = images.credit_for(v)
    if not real_photo:
        return (f'<div class="credit">Photo could not be downloaded (no internet?). It will load automatically '
                f'next time. <a href="{c["page_url"]}" target="_blank" rel="noopener">View on Wikimedia Commons</a></div>')
    who = f" · {escape(c['artist'])}" if c.get("artist") else ""
    lic = f", {escape(c['license'])}" if c.get("license") else ""
    return (f'<div class="credit">{escape(c["caption"])}. Photo: <a href="{c["page_url"]}" target="_blank" '
            f'rel="noopener">Wikimedia Commons</a>{who}{lic}</div>')


def short_mileage(v):
    """Compact mileage for cards (the full text is in the Details pop-up)."""
    if v.get("range_km"):
        return f"Up to {v['range_km']} km range"
    if v.get("kmpl"):
        prefix = "~" if "owner-reported" in (v.get("mileage") or "") else "Up to "
        return f"{prefix}{v['kmpl']:g} km/l"
    if "Non-motorized" in v["fuels"]:
        return "No fuel needed"
    return "Not verified"


def specs_html(v):
    seats = f"{v['seats']} seats"
    gearbox = "Manual & automatic" if has_automatic(v) and any(t.startswith("Manual") for t in v["transmissions"]) \
        else ("Automatic" if has_automatic(v) else (v["transmissions"][0] if v["transmissions"] else "—"))
    items = [("Fuel", " / ".join(v["fuels"])), ("Gearbox", gearbox),
             ("Mileage / range", short_mileage(v)), ("Seating", seats)]
    cells = "".join(f"<div>{escape(k)}<b>{escape(val)}</b></div>" for k, val in items)
    return f'<div class="specs">{cells}</div>'


def price_html(v):
    note = {"listed": "ex-showroom", "approximate": "ex-showroom · approx.",
            "indicative": "indicative · not verified"}[v["price_status"]]
    return f'<div class="price">{escape(price_text(v))}<small>{note}</small></div>'


# ----------------------------------------------------------------------------- cards
def vehicle_card(v, ctx, match=None):
    """One vehicle card. `ctx` makes widget keys unique when the same vehicle appears twice."""
    vid = v["id"]
    with st.container(border=True, key=f"card-{ctx}-{vid}"):
        img, real = images.get_image(v)
        st.image(img, width="stretch")

        badge = ""
        if match:
            cls = "score alt" if match["status"] == "alternative" else "score"
            label = "Alternative · " if match["status"] == "alternative" else ""
            badge = f'<span class="{cls}">{label}{match["score"]}% match</span>'
        st.markdown(
            f'<div class="card-top">{chip(v["category"])}{badge}</div>'
            f'<div class="make">{escape(v["make"])}</div><div class="model">{escape(v["model"])}</div>'
            f'{price_html(v)}{specs_html(v)}',
            unsafe_allow_html=True,
        )
        if match:
            reasons = "".join(f"<li>{escape(r)}</li>" for r in match["why"][:3])
            st.markdown(f'<div class="bar"><i style="width:{match["score"]}%"></i></div>'
                        f'<ul class="why">{reasons}</ul>', unsafe_allow_html=True)

        # horizontal container keeps the three buttons on one row, even on phones
        with st.container(horizontal=True, gap="small"):
            if st.button("Details", key=f"det-{ctx}-{vid}", width="stretch"):
                show_details(vid)
            saved = vid in st.session_state["favourites"]
            st.button("♥ Saved" if saved else "♡ Save", key=f"fav-{ctx}-{vid}", width="stretch",
                      on_click=toggle_favourite, args=(vid,), help="Save for this session")
            comparing = vid in st.session_state["compare"]
            st.button("✓ Added" if comparing else "⇄ Compare", key=f"cmp-{ctx}-{vid}", width="stretch",
                      on_click=toggle_compare, args=(vid,), help="Compare up to 3 vehicles")
        st.markdown(credit_html(v, real), unsafe_allow_html=True)


def card_grid(vehicles, ctx, matches=None, per_row=3):
    """Cards in rows of `per_row`. On phones Streamlit stacks the columns automatically."""
    for start in range(0, len(vehicles), per_row):
        cols = st.columns(per_row, gap="medium")
        for col, v in zip(cols, vehicles[start:start + per_row]):
            with col:
                vehicle_card(v, ctx, match=(matches or {}).get(v["id"]))


def preload_images(vehicles):
    """Download any missing photos up front, behind a loading spinner."""
    missing = [v for v in vehicles if v.get("image") and images.local_image_path(v) is None]
    if missing:
        with st.spinner(f"Loading {len(missing)} vehicle photo(s)…"):
            for v in missing:
                images.get_image(v)


# ----------------------------------------------------------------------------- details dialog
@st.dialog("Vehicle details", width="large")
def show_details(vid):
    v = VEHICLES_BY_ID[vid]
    match = match_for(vid)
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        img, real = images.get_image(v)
        st.image(img, width="stretch")
        st.markdown(credit_html(v, real), unsafe_allow_html=True)
    with right:
        st.markdown(f'<div class="make">{escape(v["make"])}</div>'
                    f'<div class="model" style="font-size:1.6rem">{escape(v["model"])}</div>'
                    f'{price_html(v)}'
                    f'<div class="chips">{chip(v["category"])}{chip(v["generation"])}</div>',
                    unsafe_allow_html=True)
        st.caption(PRICE_STATUS_TEXT[v["price_status"]] + ". On-road price (RTO, insurance) is higher "
                   "and varies by city — confirm with a dealer.")
        b1, b2 = st.columns(2)
        b1.button("♥ Saved" if vid in st.session_state["favourites"] else "♡ Save",
                  key=f"dlg-fav-{vid}", width="stretch", on_click=toggle_favourite, args=(vid,))
        b2.button("✓ Comparing" if vid in st.session_state["compare"] else "⇄ Add to compare",
                  key=f"dlg-cmp-{vid}", width="stretch", on_click=toggle_compare, args=(vid,))

    tabs = st.tabs(["Specifications", "Why it matches", "3D model"])
    with tabs[0]:
        rows = "".join(f"<tr><td>{escape(k)}</td><td>{escape(str(val))}</td></tr>" for k, val in spec_rows(v))
        st.markdown(f'<table class="spec-table">{rows}</table>', unsafe_allow_html=True)
        if v.get("source_url"):
            st.markdown(f'<div class="credit">Source page: <a href="{v["source_url"]}" target="_blank" '
                        f'rel="noopener">{escape(v["source"])}</a></div>', unsafe_allow_html=True)
    with tabs[1]:
        if match:
            st.markdown(f"**Match score: {match['score']}%**"
                        + (" — shown as an *alternative* because it starts above your budget."
                           if match["status"] == "alternative" else ""))
            rows = "".join(
                f'<div>{escape(label)}</div><div class="bar"><i style="width:{100 * pts / mx:.0f}%"></i></div>'
                f'<div>{pts}/{mx}</div>' for label, pts, mx in match["breakdown"])
            st.markdown(f'<div class="breakdown">{rows}</div>', unsafe_allow_html=True)
            st.markdown("".join(["<ul class='why'>"] + [f"<li>{escape(r)}</li>" for r in match["why"]] + ["</ul>"]),
                        unsafe_allow_html=True)
        else:
            st.info("Use the finder on the Home page to see how well this vehicle matches your needs. "
                    f"Scores are out of {sum(WEIGHTS.values())}.")
    with tabs[2]:
        st.caption("Stylised 3D body-type model drawn with Three.js — drag across it to rotate 360°.")
        embed_html(results_html([viewer_payload(v, score=None, why=[])]), height=520)


def vehicle_title(vid):
    return display_name(VEHICLES_BY_ID[vid])
