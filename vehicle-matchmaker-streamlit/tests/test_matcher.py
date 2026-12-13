"""Run from the project root:  python -m pytest   (or: python tests/test_matcher.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from matcher import (STRETCH, VEHICLES, WEIGHTS, compare_rows, filter_vehicles, find_matches,  # noqa: E402
                     fmt_inr, has_automatic, normalise_answers, price_text, recommend, score_vehicle,
                     validate_catalogue)

BASE = dict(budget=800000, type="Car", fuel="No preference", seats=4, road="A mix of roads", usage=["Family trips"], prio=[])


# ---------------------------------------------------------------- original tests (kept)
def test_results_respect_budget_and_type():
    names = [r["name"] for r in recommend(BASE)]
    assert names and "Toyota Innova Crysta" not in names      # Innova is over budget


def test_nothing_fits_returns_empty_list():
    assert recommend({**BASE, "budget": 1000}) == []


# ---------------------------------------------------------------- catalogue
def test_catalogue_is_valid():
    assert validate_catalogue() == []
    assert len(VEHICLES) >= 40


def test_catalogue_has_indian_brands_and_categories():
    makes = {v["make"] for v in VEHICLES}
    for brand in ["Maruti Suzuki", "Hyundai", "Tata", "Mahindra", "Toyota", "Kia", "Honda"]:
        assert brand in makes
    cats = {v["category"] for v in VEHICLES}
    assert {"Hatchback", "Sedan", "SUV", "MUV"} <= cats


def test_unverified_data_is_labelled():
    for v in VEHICLES:
        if v["source_url"] is None:
            assert v["price_status"] == "indicative", v["id"]


# ---------------------------------------------------------------- recommendations
def test_matches_never_exceed_budget():
    for budget in [100000, 500000, 800000, 1500000, 3000000]:
        res = find_matches({**BASE, "budget": budget, "type": "Any type"})
        assert all(m["price_min"] <= budget for m in res["matches"])
        assert all(budget < a["price_min"] <= budget * (1 + STRETCH) for a in res["alternatives"])
        assert all(a["status"] == "alternative" for a in res["alternatives"])


def test_scores_are_sorted_and_within_range():
    res = find_matches({**BASE, "type": "Any type", "usage": ["City commute"], "prio": ["High mileage"]})
    scores = [m["score"] for m in res["matches"]]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 100 for s in scores)


def test_breakdown_adds_up_to_score():
    res = find_matches({**BASE, "prio": ["Low running cost", "Ground clearance"]})
    for m in res["matches"]:
        assert sum(p for _, p, _ in m["breakdown"]) == m["score"]
        assert all(p <= mx for _, p, mx in m["breakdown"])
    assert sum(WEIGHTS.values()) == 100


def test_fuel_transmission_and_seat_filters():
    res = find_matches({**BASE, "budget": 3000000, "type": "Any type", "fuel": "Electric"})
    assert res["matches"] and all("Electric" in m["fuels"] for m in res["matches"])
    res = find_matches({**BASE, "budget": 3000000, "transmission": "Automatic"})
    assert all(has_automatic(m) for m in res["matches"])
    res = find_matches({**BASE, "budget": 3000000, "seats": 7})
    assert res["matches"] and all(m["seats"] >= 7 for m in res["matches"])


def test_category_filter():
    res = find_matches({**BASE, "budget": 3000000, "type": "Sedan"})
    assert res["matches"] and {m["category"] for m in res["matches"]} == {"Sedan"}
    res = find_matches({**BASE, "budget": 300000, "type": "Bullet (Royal Enfield)", "seats": 1})
    assert [m["model"] for m in res["matches"]] == ["Bullet 350"]


def test_every_match_has_reasons():
    res = find_matches({**BASE, "budget": 1500000, "usage": ["Family trips", "Highway"], "prio": ["Performance"]})
    assert all(m["why"] for m in res["matches"])


def test_rough_roads_prefer_high_ground_clearance():
    res = find_matches({**BASE, "budget": 2000000, "type": "SUV", "road": "Rural/rough roads", "prio": ["Ground clearance"]})
    top = res["matches"][0]
    assert top["ground_mm"] and top["ground_mm"] >= 190


def test_empty_result_gives_a_hint():
    res = find_matches({**BASE, "budget": 5000, "type": "Car"})
    assert res["matches"] == [] and res["notes"]


# ---------------------------------------------------------------- input validation
def test_invalid_input_is_repaired():
    a, notes = normalise_answers(dict(budget="abc", seats="x", type="Plane", fuel=None,
                                      prio=["High mileage", "Performance", "Low running cost", "Cargo capacity"]))
    assert a["budget"] == 800000 and a["seats"] == 4 and a["type"] == "Any type"
    assert len(a["prio"]) == 3 and len(notes) >= 3
    assert normalise_answers({})[0]["budget"] == 800000
    assert normalise_answers({"budget": -5})[0]["budget"] == 800000
    assert find_matches(None)["answers"]["type"] == "Any type"


def test_score_vehicle_returns_none_when_filtered():
    v = next(v for v in VEHICLES if v["category"] == "Bus")
    a, _ = normalise_answers({**BASE, "type": "Car"})
    assert score_vehicle(v, a) is None


# ---------------------------------------------------------------- helpers
def test_indian_number_formatting():
    assert fmt_inr(78947) == "₹78,947"
    assert fmt_inr(584000) == "₹5.84 lakh"
    assert fmt_inr(2500000) == "₹25 lakh"
    assert fmt_inr(12000000) == "₹1.2 crore"
    swift = next(v for v in VEHICLES if v["id"] == "maruti-swift")
    assert price_text(swift) == "₹5.84 – 8.89 lakh"


def test_browse_filter_and_compare_rows():
    suvs = filter_vehicles(categories=["SUV"], budget_max=1000000)
    assert suvs and all(v["category"] == "SUV" and v["price_min"] <= 1000000 for v in suvs)
    prices = [v["price_min"] for v in suvs]
    assert prices == sorted(prices)
    rows = compare_rows(suvs[:3])
    assert rows and all(len(values) == 3 for _, values in rows)


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
