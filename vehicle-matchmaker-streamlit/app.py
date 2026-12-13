"""
Vehicle Matchmaker - Streamlit app (Python backend + Streamlit UI + Three.js 3D viewer)

Run locally:   pip install -r requirements.txt
               python -m streamlit run app.py
Deploy free:   push to GitHub, then create the app on https://share.streamlit.io (main file: app.py)

Project layout
  app.py           pages and navigation (this file)
  ui.py            reusable UI pieces: vehicle cards, details pop-up, saved/compare lists
  matcher.py       recommendation logic (filters + scoring) - no UI code
  vehicle_data.py  the vehicle catalogue (prices, specs, photo references, sources)
  images.py        photo download/caching from Wikimedia Commons + placeholders
  viewer.py        Three.js 3D hero car and 3D vehicle models
"""
import streamlit as st

import ui
import matcher as matcher_module
import database
import admin_page
import assistant_bot
from matcher import (CATEGORY_ORDER, FUEL_OPTIONS, PRIORITY_OPTIONS, ROAD_OPTIONS, STRETCH,
                     TRANSMISSION_OPTIONS, TYPE_LABELS, TYPES, USAGE_OPTIONS, VEHICLES, VEHICLES_BY_ID,
                     WEIGHTS, compare_rows, filter_vehicles, find_matches, fmt_inr)
from viewer import hero_html, results_html, viewer_payload

# Load the editable SQLite catalogue and refresh shared in-memory objects.
database.init_db()
_catalogue = database.all_vehicles()
VEHICLES[:] = _catalogue
VEHICLES_BY_ID.clear()
VEHICLES_BY_ID.update({v["id"]: v for v in _catalogue})
matcher_module.VEHICLES[:] = _catalogue
matcher_module.VEHICLES_BY_ID.clear()
matcher_module.VEHICLES_BY_ID.update(VEHICLES_BY_ID)

st.set_page_config(page_title="Vehicle Matchmaker – find the right vehicle in India",
                   page_icon="🚗", layout="wide", initial_sidebar_state="collapsed")
ui.load_css()
ui.init_state()

PAGES = ["Home", "Browse", "Compare", "Saved", "AI Assistant", "Admin Dashboard", "How it works", "About"]
BUDGET_STEPS = [10000, 25000, 50000, 75000, 100000, 150000, 200000, 300000, 400000, 500000, 600000,
                700000, 800000, 900000, 1000000, 1200000, 1500000, 2000000, 2500000, 3000000, 4000000]
PHOTO_COUNT = sum(1 for v in VEHICLES if v.get("image"))


# ============================================================================ header / navigation
def render_header():
    left, right = st.columns([1, 2.2], vertical_alignment="center")
    with left:
        st.markdown('<div class="brand"><div class="brand-mark">⚡</div><div>Vehicle Matchmaker'
                    '<small>Smart vehicle recommendations for India</small></div></div>',
                    unsafe_allow_html=True)
    with right:
        counts = {"Compare": len(st.session_state["compare"]), "Saved": len(st.session_state["favourites"])}
        with st.container(key="navbar"):
            ui.single_choice(
                "Navigation", PAGES, key="nav", label_visibility="collapsed",
                format_func=lambda p: f"{p} ({counts[p]})" if counts.get(p) else p,
            )
    st.markdown('<div class="nav-divider"></div>', unsafe_allow_html=True)


# ============================================================================ HOME
def render_hero():
    left, right = st.columns([1, 1.1], vertical_alignment="center", gap="large")
    with left:
        cats = len({v["category"] for v in VEHICLES})
        st.markdown(
            '<div class="kicker">Vehicle Matchmaker · India</div>'
            '<div class="hero-title">Find the vehicle built for <em>your</em> life.</div>'
            '<div class="hero-sub">Tell us your budget, family size and daily routine. We compare '
            f'{len(VEHICLES)} popular Indian-market vehicles — hatchbacks, sedans, SUVs, MUVs, two-wheelers '
            'and commercial vehicles — and explain exactly why each one fits.</div>'
            '<div class="hero-stats">'
            f'<div class="stat"><b>{len(VEHICLES)}</b><span>vehicles</span></div>'
            f'<div class="stat"><b>{cats}</b><span>categories</span></div>'
            f'<div class="stat"><b>{PHOTO_COUNT}</b><span>verified photos</span></div>'
            '<div class="stat"><b>2026</b><span>prices</span></div></div>'
            '<a class="cta" href="#finder">Find my match →</a>',
            unsafe_allow_html=True,
        )
    with right:
        ui.embed_html(hero_html(), height=470)


def render_finder():
    st.markdown('<div id="finder" class="anchor"></div><div class="section-title">Tell us what you need</div>'
                '<div class="section-sub">Fill in what matters — every field has a sensible default.</div>',
                unsafe_allow_html=True)
    with st.form("finder"):
        budget = st.select_slider("Maximum budget (ex-showroom)", options=BUDGET_STEPS, value=800000,
                                  format_func=fmt_inr,
                                  help="We also show up to 3 'stretch' options that start slightly above this.")
        c1, c2, c3, c4 = st.columns(4)
        vtype = c1.selectbox("Vehicle type", list(TYPES), format_func=lambda t: TYPE_LABELS.get(t, t))
        fuel = c2.selectbox("Fuel", FUEL_OPTIONS)
        gearbox = c3.selectbox("Transmission", TRANSMISSION_OPTIONS,
                               help="Automatic includes AMT, CVT, DCT, torque-converter and EV gearboxes.")
        seats = c4.number_input("Seats needed", min_value=1, max_value=40, value=4, step=1)
        c5, c6 = st.columns([1, 2])
        road = c5.selectbox("Roads you drive on", ROAD_OPTIONS, index=3)
        usage = c6.multiselect("Daily usage", USAGE_OPTIONS, placeholder="e.g. City commute, Family trips")
        prio = st.multiselect("Top priorities (up to 3)", PRIORITY_OPTIONS, max_selections=3,
                              placeholder="e.g. High mileage, Low running cost")
        submitted = st.form_submit_button("Find my match →", type="primary", width="stretch")

    if submitted:
        with st.spinner("Comparing vehicles against your needs…"):
            st.session_state["result"] = find_matches(dict(
                budget=budget, type=vtype, fuel=fuel, transmission=gearbox, seats=seats,
                road=road, usage=usage, prio=prio))
            st.session_state["sort"] = "Best match"


def _sorted(vehicles, how):
    if how == "Lowest price":
        return sorted(vehicles, key=lambda v: v["price_min"])
    if how == "Best mileage":
        return sorted(vehicles, key=lambda v: -(v["kmpl"] or 0))
    return vehicles  # already sorted by score


def render_results():
    result = st.session_state.get("result")
    if not result:
        return
    a = result["answers"]
    st.markdown('<div id="results" class="anchor"></div><div class="section-title">Your top matches</div>',
                unsafe_allow_html=True)
    chips = [f"Budget up to {fmt_inr(a['budget'])}", TYPE_LABELS.get(a["type"], a["type"]),
             f"{a['seats']}+ seats", a["road"]]
    if a["fuel"] != "No preference":
        chips.append(a["fuel"])
    if a["transmission"] != "No preference":
        chips.append(a["transmission"])
    chips += a["usage"] + a["prio"]
    st.markdown('<div class="chips">' + "".join(ui.chip(c, "accent") for c in chips) + "</div>",
                unsafe_allow_html=True)
    for note in result["notes"]:
        st.info(note, icon="ℹ️")

    matches, alts = result["matches"], result["alternatives"]
    if not matches:
        st.markdown('<div class="empty"><b>No vehicle fits all of those requirements.</b>'
                    'Try a higher budget, fewer seats, "No preference" for fuel/gearbox, or "Any type".</div>',
                    unsafe_allow_html=True)
    else:
        top = st.columns([2, 1], vertical_alignment="bottom")
        top[0].caption(f"{len(matches)} vehicle(s) within your budget, ranked by match score out of 100. "
                       "Tap **Details** for full specs and the score breakdown.")
        with top[1]:
            sort = ui.single_choice("Sort by", ["Best match", "Lowest price", "Best mileage"],
                                    key="sort", label_visibility="collapsed")
        shown = _sorted(matches, sort)
        ui.preload_images(shown + alts)
        tab_cards, tab_3d = st.tabs(["Photo cards", "3D showroom"])
        with tab_cards:
            ui.card_grid(shown, "res", matches={m["id"]: m for m in matches})
        with tab_3d:
            st.caption("Stylised 3D models drawn in code to show each body type. Drag across a model to rotate it.")
            payload = [viewer_payload(m, score=m["score"], why=m["why"][:3]) for m in shown]
            ui.embed_html(results_html(payload), height=((len(payload) + 2) // 3) * 540 + 60)

    if alts:
        st.markdown('<div class="section-title" style="font-size:1.2rem">Slightly above budget — alternatives</div>'
                    f'<div class="section-sub">These start up to {int(STRETCH * 100)} % above your budget. '
                    'They are listed separately so they are never confused with in-budget matches.</div>',
                    unsafe_allow_html=True)
        if not matches:
            ui.preload_images(alts)
        ui.card_grid(alts, "alt", matches={m["id"]: m for m in alts})


def page_home():
    render_hero()
    render_finder()
    render_results()


# ============================================================================ BROWSE
def page_browse():
    st.markdown('<div class="section-title">Browse the catalogue</div>'
                '<div class="section-sub">Filter every vehicle by category, budget, fuel and gearbox.</div>',
                unsafe_allow_html=True)
    cats = st.pills("Category", CATEGORY_ORDER, selection_mode="multi", key="browse_cats",
                    help="Leave empty to show every category.")
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    lo, hi = c1.select_slider("Price range (starting price)", options=BUDGET_STEPS,
                              value=(BUDGET_STEPS[0], BUDGET_STEPS[-1]), format_func=fmt_inr, key="browse_budget")
    fuel = c2.selectbox("Fuel", FUEL_OPTIONS, key="browse_fuel")
    gearbox = c3.selectbox("Transmission", TRANSMISSION_OPTIONS, key="browse_gear")
    sort = c4.selectbox("Sort", ["Price: low to high", "Price: high to low", "Mileage (claimed)", "Name"],
                        key="browse_sort")
    budget_min = 0 if lo == BUDGET_STEPS[0] else lo
    vehicles = filter_vehicles(categories=cats or None, fuel=fuel, transmission=gearbox,
                               budget_min=budget_min, budget_max=hi, sort=sort)
    st.caption(f"Showing **{len(vehicles)}** of {len(VEHICLES)} vehicles.")
    if not vehicles:
        st.markdown('<div class="empty"><b>Nothing matches these filters.</b>Widen the price range or '
                    'remove a category.</div>', unsafe_allow_html=True)
        return
    ui.preload_images(vehicles)
    ui.card_grid(vehicles, "browse")


# ============================================================================ COMPARE
def page_compare():
    st.markdown('<div class="section-title">Compare side by side</div>'
                f'<div class="section-sub">Pick up to {ui.MAX_COMPARE} vehicles with the ⇄ Compare button '
                'on any card.</div>', unsafe_allow_html=True)
    ids = list(st.session_state["compare"])
    if len(ids) < 2:
        st.markdown('<div class="empty"><b>Add at least two vehicles to compare.</b>'
                    f'You have selected {len(ids)} so far.</div>', unsafe_allow_html=True)
        st.button("Go to Browse", on_click=ui.go_to, args=("Browse",))
        if ids:
            ui.card_grid([VEHICLES_BY_ID[i] for i in ids], "cmp")
        return

    vehicles = [VEHICLES_BY_ID[i] for i in ids]
    ui.preload_images(vehicles)
    cols = st.columns(len(vehicles), gap="medium")
    for col, v in zip(cols, vehicles):
        with col:
            img, real = ui.images.get_image(v)
            st.image(img, width="stretch")
            st.markdown(f'<div class="make">{v["make"]}</div><div class="model">{v["model"]}</div>'
                        f'{ui.price_html(v)}', unsafe_allow_html=True)
            st.button("Remove", key=f"rm-{v['id']}", on_click=ui.toggle_compare, args=(v["id"],),
                      width="stretch")

    rows = compare_rows(vehicles)
    # highlight the lowest starting price and the best claimed mileage
    cheapest = min(range(len(vehicles)), key=lambda i: vehicles[i]["price_min"])
    kmpls = [v["kmpl"] or 0 for v in vehicles]
    best_kmpl = kmpls.index(max(kmpls)) if max(kmpls) > 0 else None
    head = "".join(f"<th>{ui.escape(ui.vehicle_title(i))}</th>" for i in ids)
    body = ""
    scores = [ui.match_for(i) for i in ids]
    if any(scores):
        body += "<tr><td>Match score</td>" + "".join(
            f"<td>{s['score']}%</td>" if s else "<td>—</td>" for s in scores) + "</tr>"
    for label, values in rows:
        cells = ""
        for i, value in enumerate(values):
            best = (label == "Ex-showroom price" and i == cheapest) or (label == "Mileage / range" and i == best_kmpl)
            cells += f'<td class="{"best" if best else ""}">{ui.escape(str(value))}</td>'
        body += f"<tr><td>{ui.escape(label)}</td>{cells}</tr>"
    st.markdown(f'<div class="cmp-wrap"><table class="cmp-table"><tr><th></th>{head}</tr>{body}</table></div>',
                unsafe_allow_html=True)
    st.caption("Green = lowest starting price / highest claimed mileage. Claimed figures come from manufacturer "
               "tests and real-world results are usually lower.")
    st.button("Clear comparison", on_click=lambda: st.session_state["compare"].clear())


# ============================================================================ SAVED
def page_saved():
    st.markdown('<div class="section-title">Saved vehicles</div>'
                '<div class="section-sub">Vehicles you saved with ♡ during this session. They are kept until '
                'you close or refresh the browser tab (no account needed).</div>', unsafe_allow_html=True)
    ids = list(st.session_state["favourites"])
    if not ids:
        st.markdown('<div class="empty"><b>No saved vehicles yet.</b>Tap ♡ Save on any card to keep it here.</div>',
                    unsafe_allow_html=True)
        st.button("Browse vehicles", on_click=ui.go_to, args=("Browse",))
        return
    vehicles = [VEHICLES_BY_ID[i] for i in ids]
    ui.preload_images(vehicles)
    ui.card_grid(vehicles, "fav", matches={i: m for i in ids if (m := ui.match_for(i))})
    c1, c2 = st.columns(2)
    c1.button("Compare saved vehicles", width="stretch",
              on_click=lambda: (st.session_state.__setitem__("compare", ids[:ui.MAX_COMPARE]), ui.go_to("Compare")))
    c2.button("Clear saved list", width="stretch", on_click=lambda: st.session_state["favourites"].clear())




# ============================================================================ AI ASSISTANT
def page_ai_assistant():
    st.markdown('<div class="section-title">AI Vehicle Assistant</div><div class="section-sub">Ask about vehicle prices, mileage, fuel, seating, comparisons or recommendations.</div>', unsafe_allow_html=True)
    st.caption("The assistant uses the live website catalogue. Add an OPENAI_API_KEY in your environment to enable AI-generated conversations; without it, the built-in Python assistant still works.")
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = [{"role":"assistant","content":"Hi! Tell me your budget and what kind of vehicle you need. For example: ‘Suggest an SUV under 15 lakh’ or ‘Which vehicles have the best mileage?’"}]
    for msg in st.session_state["chat_history"]:
        with st.chat_message(msg["role"]): st.markdown(msg["content"])
    prompt = st.chat_input("Ask about vehicles...")
    if prompt:
        st.session_state["chat_history"].append({"role":"user","content":prompt})
        with st.chat_message("user"): st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Checking the vehicle catalogue..."):
                reply = assistant_bot.answer(prompt, VEHICLES)
            st.markdown(reply)
        st.session_state["chat_history"].append({"role":"assistant","content":reply})


# ============================================================================ ADMIN DASHBOARD
def page_admin():
    admin_page.render_admin(VEHICLES)


# ============================================================================ HOW IT WORKS
def page_how():
    st.markdown('<div class="section-title">How it works</div>'
                '<div class="section-sub">A transparent, rule-based recommendation engine written in Python — '
                'no paid APIs and no black box.</div>', unsafe_allow_html=True)
    steps = [
        ("1", "You describe your needs", "Budget, vehicle type, fuel, gearbox, seats, roads, daily usage "
                                         "and up to three priorities. Invalid or missing values get safe defaults."),
        ("2", "Hard filters", "Vehicles of the wrong type, without your fuel or gearbox, or with too few seats "
                              "are removed. Anything starting more than 15 % above your budget is removed too."),
        ("3", "Scoring out of 100", "Every remaining vehicle earns points for budget fit, usage, seating, "
                                    "road type and your priorities (table below)."),
        ("4", "Ranked & explained", "Results are sorted by score, each with plain-English reasons. Vehicles just "
                                    "above budget are shown separately as clearly-labelled alternatives."),
    ]
    cols = st.columns(4, gap="medium")
    for col, (num, title, text) in zip(cols, steps):
        col.markdown(f'<div class="panel"><div class="step-num">{num}</div><h4>{title}</h4><p>{text}</p></div>',
                     unsafe_allow_html=True)

    st.markdown('<div class="section-title" style="font-size:1.2rem">Scoring weights</div>', unsafe_allow_html=True)
    explain = {
        "Budget fit": "Within budget earns 20–30 points (using more of the budget usually means a better-equipped "
                      "vehicle). Stretch alternatives earn only 8.",
        "Daily usage": "Share of your selected usage needs the vehicle is suited to.",
        "Seating": "Full points when it has enough seats without being far too big.",
        "Road type": "Ground clearance for rough roads, highway ability, or compact size for the city.",
        "Priorities": "Your top priorities share these points equally (e.g. ≥ 20 km/l counts as high mileage for cars).",
    }
    rows = "".join(f"<tr><td>{k}</td><td><b>{w}</b></td><td>{explain[k]}</td></tr>" for k, w in WEIGHTS.items())
    st.markdown(f'<div class="cmp-wrap"><table class="cmp-table"><tr><th>Factor</th><th>Max points</th>'
                f'<th>How it is judged</th></tr>{rows}</table></div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2, gap="medium")
    c1.markdown('<div class="panel"><h4>Where the data comes from</h4><p>Ex-showroom prices and claimed figures '
                'were collected from public Indian listings (V3Cars, Autocar India, CarWale / CarDekho, BikeWale and '
                'others) in 2026. Every vehicle shows its source and the month it was checked. Values we could not '
                'verify are shown as <b>“Not verified”</b>, and unverified prices are labelled '
                '<b>indicative</b>.</p></div>', unsafe_allow_html=True)
    c2.markdown('<div class="panel"><h4>Photos and 3D models</h4><p>Photos are specific, freely licensed '
                'Wikimedia Commons files chosen to show the correct model (some show an earlier facelift — the '
                'caption says so). Where no verified photo exists we show a clean placeholder instead of a '
                'random car. The 3D models are stylised body-type shapes drawn with Three.js.</p></div>',
                unsafe_allow_html=True)


# ============================================================================ ABOUT
def page_about():
    st.markdown('<div class="section-title">About Vehicle Matchmaker</div>', unsafe_allow_html=True)
    c1, c2 = st.columns([1.3, 1], gap="large")
    c1.markdown(
        '<div class="panel"><h4>What it does</h4><p>Buying a vehicle in India means choosing between dozens of '
        'models, fuels and variants. Vehicle Matchmaker turns your budget and daily routine into a short, '
        'ranked list of suitable vehicles — from a ₹78,000 scooter to a family MUV — and explains why each one '
        'fits. You can browse the whole catalogue, save favourites, compare up to three vehicles side by side '
        'and spin a 3D model of each body type.</p>'
        '<h4>Who built it</h4><p>A college project by a team of three students, built with Python and '
        'Streamlit. It is a learning project and not a commercial service: always confirm prices, '
        'availability and specifications with an authorised dealer before buying.</p></div>',
        unsafe_allow_html=True)
    c2.markdown(
        '<div class="panel"><h4>Technology</h4><ul>'
        '<li><b>Python</b> – recommendation engine and data</li>'
        '<li><b>Streamlit</b> – web interface, forms and session state</li>'
        '<li><b>Three.js</b> – interactive 3D hero car and models</li>'
        '<li><b>Pillow</b> – photo cropping and placeholders</li>'
        '<li><b>Wikimedia Commons</b> – openly licensed photos</li></ul>'
        '<h4>Limitations</h4><ul><li>Prices change often and differ by city.</li>'
        '<li>Claimed mileage is measured in lab tests; real-world figures are lower.</li>'
        '<li>Saved and compared vehicles last for one browser session.</li></ul></div>',
        unsafe_allow_html=True)


# ============================================================================ footer + router
def render_footer():
    st.markdown(
        '<div class="footer"><b>Disclaimer:</b> prices are ex-showroom figures taken from public listings in 2026 '
        '(each vehicle shows its source and date); “approx.” and “indicative” prices are less certain. '
        'Specifications are manufacturer-claimed. Photos: Wikimedia Commons contributors — author and licence are '
        'linked under each photo. Vehicle Matchmaker is a student project and is not affiliated with any '
        'manufacturer.</div>', unsafe_allow_html=True)


render_header()
{
    "Home": page_home, "Browse": page_browse, "Compare": page_compare, "Saved": page_saved,
    "AI Assistant": page_ai_assistant, "Admin Dashboard": page_admin,
    "How it works": page_how, "About": page_about,
}.get(st.session_state.get("nav") or st.session_state.get("_nav_last", "Home"), page_home)()
render_footer()
