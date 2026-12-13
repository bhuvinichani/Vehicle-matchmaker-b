"""
Recommendation logic for Vehicle Matchmaker (pure Python - no Streamlit code here,
so it can be unit-tested on its own).

HOW A RECOMMENDATION IS MADE
----------------------------
1. normalise_answers()  cleans the form input (bad or missing values get safe defaults).
2. passes_filters()     removes vehicles that cannot work at all: wrong vehicle type,
                        wrong fuel, wrong gearbox, or too few seats.
3. score_vehicle()      gives every remaining vehicle points out of 100:

        Budget fit ........ 30   (cheaper than budget = good; using more of it = better car)
        Daily usage ....... 25   (how many of the user's usage needs the vehicle suits)
        Seating ........... 15   (enough seats, without being far too big)
        Road type ......... 10   (ground clearance / highway ability / city size)
        Priorities ........ 20   (the user's top-3 priorities, shared equally)

   Vehicles whose starting price is up to 15 % above the budget are NOT mixed into the
   results - they are returned separately and clearly labelled as "stretch alternatives".
4. find_matches()       sorts by score and returns matches + alternatives + notes.
"""
import re

from vehicle_data import VEHICLES, VEHICLES_BY_ID  # noqa: F401  (re-exported for app.py / tests)

# ----------------------------------------------------------------------------- options
CAR_BODIES = ["Hatchback", "Sedan", "SUV", "MUV"]
TWO_WHEELERS = ["Scooter", "Motorcycle"]

# Form "vehicle type" -> catalogue categories (None = any type). Keys kept from the original project.
TYPES = {
    "Any type": None,
    "Car": CAR_BODIES,
    "Hatchback": ["Hatchback"],
    "Sedan": ["Sedan"],
    "SUV": ["SUV"],
    "MUV": ["MUV"],
    "Scooter": ["Scooter"],
    "Motorcycle": ["Motorcycle"],
    "Bullet (Royal Enfield)": ["Motorcycle"],
    "Cycle": ["Bicycle"],
    "Auto-rickshaw": ["Three-wheeler"],
    "Van": ["Van"],
    "Truck": ["Truck"],
    "Bus": ["Bus"],
}
TYPE_LABELS = {
    "Car": "Car (any body type)", "MUV": "MUV / MPV (6–8 seats)", "Cycle": "Bicycle",
    "Auto-rickshaw": "Auto-rickshaw (3-wheeler)",
}
CATEGORY_ORDER = ["Hatchback", "Sedan", "SUV", "MUV", "Scooter", "Motorcycle", "Bicycle",
                  "Three-wheeler", "Van", "Truck", "Bus"]

FUEL_OPTIONS = ["No preference", "Petrol", "Diesel", "CNG", "Electric", "Hybrid", "Non-motorized"]
TRANSMISSION_OPTIONS = ["No preference", "Manual", "Automatic"]
USAGE_OPTIONS = ["City commute", "Daily long commute", "Family trips", "Small family", "Large family",
                 "Highway", "Mixed use", "Rural roads", "Business", "Goods transport",
                 "Commercial passenger transport", "Institutional transport", "Short errands"]
ROAD_OPTIONS = ["Mostly city roads", "Mostly highways", "Rural/rough roads", "A mix of roads"]
PRIORITY_OPTIONS = ["Low running cost", "High mileage", "Low purchase price", "Passenger comfort",
                    "Cargo capacity", "Performance", "Ground clearance", "Easy city driving"]

WEIGHTS = {"Budget fit": 30, "Daily usage": 25, "Seating": 15, "Road type": 10, "Priorities": 20}
STRETCH = 0.15            # alternatives may start up to 15 % above the budget
MAX_PRIORITIES = 3

DEFAULT_ANSWERS = dict(budget=800000, type="Any type", fuel="No preference", transmission="No preference",
                       seats=4, road="A mix of roads", usage=[], prio=[])


# ----------------------------------------------------------------------------- formatting helpers
def fmt_inr(amount):
    """Rupees in Indian style: 78947 -> '₹78,947', 584000 -> '₹5.84 lakh', 25000000 -> '₹2.5 crore'."""
    amount = int(round(amount))
    if amount >= 10_000_000:
        return f"₹{amount / 10_000_000:.2f}".rstrip("0").rstrip(".") + " crore"
    if amount >= 100_000:
        return f"₹{amount / 100_000:.2f}".rstrip("0").rstrip(".") + " lakh"
    s = str(amount)
    if len(s) <= 3:
        return "₹" + s
    head, tail = s[:-3], s[-3:]
    head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
    return f"₹{head},{tail}"


def price_text(v):
    """'₹5.84 – 8.89 lakh' style range (or a single price)."""
    if v["price_min"] == v["price_max"]:
        return fmt_inr(v["price_min"])
    lo, hi = fmt_inr(v["price_min"]), fmt_inr(v["price_max"])
    if lo.endswith(" lakh") and hi.endswith(" lakh"):
        return f"{lo[:-5]} – {hi[1:]}"
    return f"{lo} – {hi}"


def display_name(v):
    return f"{v['make']} {v['model']}"


def has_automatic(v):
    return any(t.startswith("Automatic") for t in v["transmissions"])


def has_manual(v):
    return any(t.startswith("Manual") for t in v["transmissions"])


def leading_number(text):
    """'198 mm' -> 198.0, 'Variant-dependent' -> 0.0 (kept from the original project)."""
    m = re.match(r"\s*(\d+(?:\.\d+)?)", str(text))
    return float(m.group(1)) if m else 0.0


def spec_rows(v):
    """(label, value) pairs for detail views. Unknown values are shown honestly as 'Not verified'."""
    nv = "Not verified"
    rows = [
        ("Category", v["category"]),
        ("Model / version", v["generation"]),
        ("Ex-showroom price", price_text(v) + PRICE_STATUS_SUFFIX[v["price_status"]]),
        ("Fuel", ", ".join(v["fuels"])),
        ("Transmission", ", ".join(v["transmissions"])),
        ("Mileage / range", v["mileage"] or nv),
        ("Seating capacity", f"Up to {v['seats']}"),
        ("Engine / motor", v["engine"] or nv),
        ("Power", v["power"] or nv),
        ("Ground clearance", f"{v['ground_mm']} mm" if v["ground_mm"] else nv),
        ("Boot space", f"{v['boot_l']} litres" if v["boot_l"] else nv),
        ("Safety rating", v["safety"] or "Not listed in our sources"),
        ("Data source", f"{v['source']} (checked {v['checked']})"),
    ]
    return rows


PRICE_STATUS_SUFFIX = {"listed": "", "approximate": " (approx.)", "indicative": " (indicative – not verified)"}
PRICE_STATUS_TEXT = {
    "listed": "Price as listed by the source on the date shown",
    "approximate": "Approximate price – listing date could not be confirmed",
    "indicative": "Indicative only – this price has not been verified",
}


# ----------------------------------------------------------------------------- input validation
def normalise_answers(raw):
    """Return (answers, notes). Fixes missing/invalid input instead of crashing."""
    raw = dict(raw or {})
    a, notes = dict(DEFAULT_ANSWERS), []

    try:
        budget = int(float(raw.get("budget", a["budget"])))
        if budget <= 0:
            raise ValueError
        a["budget"] = min(max(budget, 5000), 50_000_000)
    except (TypeError, ValueError):
        notes.append(f"Budget was missing or invalid, so {fmt_inr(a['budget'])} was used.")

    for key, options in (("type", TYPES), ("fuel", FUEL_OPTIONS), ("transmission", TRANSMISSION_OPTIONS),
                         ("road", ROAD_OPTIONS)):
        value = raw.get(key, a[key])
        if value in options:
            a[key] = value
        elif key in raw:
            notes.append(f"Unknown {key} '{value}' was ignored.")

    try:
        a["seats"] = min(max(int(raw.get("seats", a["seats"])), 1), 60)
    except (TypeError, ValueError):
        notes.append("Seats value was invalid, so 4 seats was used.")

    a["usage"] = [u for u in (raw.get("usage") or []) if u in USAGE_OPTIONS]
    prio = [p for p in (raw.get("prio") or []) if p in PRIORITY_OPTIONS]
    if len(prio) > MAX_PRIORITIES:
        notes.append(f"Only the first {MAX_PRIORITIES} priorities were used.")
    a["prio"] = prio[:MAX_PRIORITIES]
    return a, notes


# ----------------------------------------------------------------------------- filtering
def passes_filters(v, a):
    """Hard filters. Returns (True, '') or (False, reason)."""
    wanted = TYPES.get(a["type"])
    if wanted and v["category"] not in wanted:
        return False, "different vehicle type"
    if a["type"].startswith("Bullet") and "Bullet" not in v["model"]:
        return False, "not a Royal Enfield Bullet"
    if a["fuel"] != "No preference" and a["fuel"] not in v["fuels"]:
        return False, f"no {a['fuel']} option"
    if a["transmission"] == "Automatic" and not has_automatic(v):
        return False, "no automatic gearbox"
    if a["transmission"] == "Manual" and not has_manual(v):
        return False, "no manual gearbox"
    if v["seats"] < a["seats"]:
        return False, "not enough seats"
    return True, ""


# ----------------------------------------------------------------------------- priorities
def _priority_check(p, v, a):
    """Return (satisfied: bool, reason text)."""
    two_wheeler = v["category"] in TWO_WHEELERS
    kmpl = v["kmpl"]
    if p == "Low running cost":
        cheap_fuel = [f for f in v["fuels"] if f in ("Electric", "CNG", "Hybrid", "Non-motorized")]
        if cheap_fuel:
            return True, f"{' / '.join(cheap_fuel)} option keeps running costs low"
        if kmpl and (kmpl >= 45 if two_wheeler else kmpl >= 20):
            return True, f"Claimed {kmpl:g} km/l keeps fuel bills low"
        return False, ""
    if p == "High mileage":
        if "Non-motorized" in v["fuels"]:
            return True, "Needs no fuel at all"
        if kmpl and (kmpl >= 45 if two_wheeler else kmpl >= 20):
            return True, f"High claimed mileage (up to {kmpl:g} km/l)"
        return False, ""
    if p == "Low purchase price":
        if v["price_min"] <= 0.7 * a["budget"]:
            return True, "Leaves at least 30 % of your budget unspent"
        return False, ""
    if p == "Passenger comfort":
        if v["category"] in ("Sedan", "SUV", "MUV") and v["seats"] >= 5:
            return True, f"Roomy {v['category'].lower()} body for passengers"
        return False, ""
    if p == "Cargo capacity":
        if v["category"] in ("Van", "Truck", "MUV"):
            return True, f"{v['category']} body gives plenty of load space"
        if v["boot_l"] and v["boot_l"] >= 380:
            return True, f"Large {v['boot_l']}-litre boot"
        return False, ""
    if p == "Performance":
        ps = v["power_ps"] or 0
        if ps >= 110 or (v["category"] == "Motorcycle" and ps >= 15):
            return True, f"Strong engine (up to {v['power']})"
        return False, ""
    if p == "Ground clearance":
        if v["ground_mm"] and v["ground_mm"] >= 190:
            return True, f"High {v['ground_mm']} mm ground clearance"
        return False, ""
    if p == "Easy city driving":
        if v["compact"]:
            extra = " with an automatic option" if has_automatic(v) else ""
            return True, f"Compact size, easy to park{extra}"
        return False, ""
    return False, ""


# ----------------------------------------------------------------------------- scoring
def score_vehicle(v, a):
    """
    Score one vehicle for the (already normalised) answers `a`.
    Returns None if the vehicle is filtered out or too expensive, otherwise a dict:
        score (0-100), status ('match' or 'alternative'), why (reasons), breakdown (label, points, max)
    """
    ok, _ = passes_filters(v, a)
    if not ok:
        return None

    why, breakdown = [], []
    budget = a["budget"]

    # 1) Budget fit (30)
    ratio = v["price_min"] / budget
    if ratio <= 1:
        status = "match"
        pts = 20 + round(10 * ratio)
        if v["price_max"] <= budget:
            why.append(f"Every variant fits your {fmt_inr(budget)} budget")
        else:
            why.append(f"Starts at {fmt_inr(v['price_min'])}, within your {fmt_inr(budget)} budget")
    elif ratio <= 1 + STRETCH:
        status = "alternative"
        pts = 8
        why.append(f"Starts {fmt_inr(v['price_min'] - budget)} above your budget – shown only as an alternative")
    else:
        return None
    breakdown.append(("Budget fit", pts, WEIGHTS["Budget fit"]))

    # 2) Daily usage (25)
    if a["usage"]:
        hits = [u for u in a["usage"] if u in v["use"]]
        pts = round(WEIGHTS["Daily usage"] * len(hits) / len(a["usage"]))
        if hits:
            why.append("Suits " + ", ".join(h.lower() for h in hits))
    else:
        pts = 12  # neutral when the user did not say
    breakdown.append(("Daily usage", pts, WEIGHTS["Daily usage"]))

    # 3) Seating (15)
    extra = v["seats"] - a["seats"]
    if extra <= 2:
        pts = 15
        why.append(f"{v['seats']} seats covers your {a['seats']}")
    elif extra <= 5:
        pts = 11
    else:
        pts = 7
    breakdown.append(("Seating", pts, WEIGHTS["Seating"]))

    # 4) Road type (10)
    road, gc = a["road"], v["ground_mm"]
    if road == "Rural/rough roads":
        if gc and gc >= 190:
            pts = 10
            why.append(f"{gc} mm ground clearance for rough roads")
        elif (gc and gc >= 170) or "Rural roads" in v["use"]:
            pts = 7
        else:
            pts = 3 if gc else 4
    elif road == "Mostly highways":
        if "Highway" in v["use"]:
            pts = 10
            why.append("Comfortable on highways")
        else:
            pts = 8 if (v["power_ps"] or 0) >= 100 else 4
    elif road == "Mostly city roads":
        pts = 10 if v["compact"] else 5
        if v["compact"]:
            why.append("Compact size suits city traffic")
    else:  # a mix of roads
        pts = 10 if "Mixed use" in v["use"] else 7
    breakdown.append(("Road type", pts, WEIGHTS["Road type"]))

    # 5) Priorities (20)
    if a["prio"]:
        share = WEIGHTS["Priorities"] / len(a["prio"])
        pts = 0
        for p in a["prio"]:
            hit, reason = _priority_check(p, v, a)
            if hit:
                pts += share
                why.append(reason)
        pts = round(pts)
    else:
        pts = 10  # neutral
    breakdown.append(("Priorities", pts, WEIGHTS["Priorities"]))

    # Small extra reasons that help the user decide (no points)
    if a["fuel"] != "No preference":
        why.append(f"Offers {a['fuel']} as you asked")
    if a["transmission"] == "Automatic":
        auto = [t for t in v["transmissions"] if t.startswith("Automatic")]
        why.append(f"{auto[0]} available")

    score = max(0, min(100, sum(b[1] for b in breakdown)))
    return dict(score=score, status=status, why=why, breakdown=breakdown)


def _rank(answers):
    ranked = []
    for v in VEHICLES:
        result = score_vehicle(v, answers)
        if result:
            ranked.append({**v, "name": display_name(v), **result})
    ranked.sort(key=lambda r: (-r["score"], r["price_min"]))
    return ranked


def find_matches(raw_answers, limit=9, alt_limit=3):
    """Main entry point used by the app."""
    answers, notes = normalise_answers(raw_answers)
    ranked = _rank(answers)
    matches = [r for r in ranked if r["status"] == "match"][:limit]
    alternatives = [r for r in ranked if r["status"] == "alternative"][:alt_limit]
    if not matches:
        notes.append(empty_result_hint(answers))
    return dict(answers=answers, matches=matches, alternatives=alternatives, notes=notes)


def recommend(answers, limit=6):
    """Original API: the best `limit` vehicles *within budget* (alternatives excluded)."""
    a, _ = normalise_answers(answers)
    return [r for r in _rank(a) if r["status"] == "match"][:limit]


def empty_result_hint(a):
    """Explain why nothing matched, so the user knows what to change."""
    reasons = {}
    for v in VEHICLES:
        ok, why = passes_filters(v, a)
        if not ok:
            reasons[why] = reasons.get(why, 0) + 1
        elif v["price_min"] > a["budget"] * (1 + STRETCH):
            reasons["over budget"] = reasons.get("over budget", 0) + 1
    top = max(reasons, key=reasons.get) if reasons else "over budget"
    tips = {
        "over budget": "Most vehicles cost more than your budget – try increasing it.",
        "not enough seats": "Few vehicles have that many seats – try fewer seats or a Van/Bus/MUV.",
        "different vehicle type": "Try 'Any type' or a different vehicle type.",
    }
    return tips.get(top, "Try relaxing the fuel or gearbox filter, or choose 'Any type'.")


# ----------------------------------------------------------------------------- browse / compare
def filter_vehicles(categories=None, fuel="No preference", transmission="No preference",
                    budget_min=0, budget_max=None, sort="Price: low to high"):
    """Catalogue filter for the Browse page (no scoring)."""
    out = []
    for v in VEHICLES:
        if categories and v["category"] not in categories:
            continue
        if fuel != "No preference" and fuel not in v["fuels"]:
            continue
        if transmission == "Automatic" and not has_automatic(v):
            continue
        if transmission == "Manual" and not has_manual(v):
            continue
        if v["price_min"] < budget_min:
            continue
        if budget_max is not None and v["price_min"] > budget_max:
            continue
        out.append({**v, "name": display_name(v)})
    if sort == "Price: high to low":
        out.sort(key=lambda r: -r["price_min"])
    elif sort == "Name":
        out.sort(key=lambda r: r["name"])
    elif sort == "Mileage (claimed)":
        out.sort(key=lambda r: -(r["kmpl"] or 0))
    else:
        out.sort(key=lambda r: r["price_min"])
    return out


def compare_rows(vehicles):
    """Rows for the side-by-side comparison table: [(label, [value per vehicle]), ...]."""
    if not vehicles:
        return []
    labels = [label for label, _ in spec_rows(vehicles[0])]
    table = {label: [] for label in labels}
    for v in vehicles:
        for label, value in spec_rows(v):
            table[label].append(value)
    return [(label, table[label]) for label in labels]


def validate_catalogue():
    """Return a list of problems in vehicle_data.py (empty list = all good). Used by the tests."""
    problems, seen = [], set()
    required = ["id", "make", "model", "category", "price_min", "price_max", "price_status", "fuels",
                "transmissions", "seats", "use", "art", "color", "source", "checked"]
    for v in VEHICLES:
        name = v.get("id", "?")
        for key in required:
            if key not in v:
                problems.append(f"{name}: missing '{key}'")
        if name in seen:
            problems.append(f"{name}: duplicate id")
        seen.add(name)
        if v.get("category") not in CATEGORY_ORDER:
            problems.append(f"{name}: unknown category {v.get('category')}")
        if v.get("price_min", 0) <= 0 or v.get("price_min", 0) > v.get("price_max", 0):
            problems.append(f"{name}: bad price range")
        if v.get("price_status") not in PRICE_STATUS_TEXT:
            problems.append(f"{name}: bad price_status")
        for f in v.get("fuels", []):
            if f not in FUEL_OPTIONS:
                problems.append(f"{name}: unknown fuel {f}")
        for u in v.get("use", []):
            if u not in USAGE_OPTIONS:
                problems.append(f"{name}: unknown usage tag {u}")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v.get("color", "")):
            problems.append(f"{name}: bad colour")
    return problems
