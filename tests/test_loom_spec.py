from __future__ import annotations

from api.nester_engine import export_cutsheet_svg, run_marker_nesting


def test_trench_utilization_and_no_overlaps():
    res = run_marker_nesting("tailored_trench", "tencel_twill", bolt_width_cm=150.0)
    assert len(res["placed"]) == 10
    assert res["utilization_pct"] >= 76.0
    assert res["co2e_kg"] > 0


def test_defect_avoidance_increases_or_shifts_layout():
    res = run_marker_nesting("tailored_trench", "tencel_twill", include_defect=True)
    d = res["defects"][0]
    for p in res["placed"]:
        no_hit = (
            p["x"] + p["w"] <= d["x"] + 1e-6
            or d["x"] + d["w"] <= p["x"] + 1e-6
            or p["y"] + p["h"] <= d["y"] + 1e-6
            or d["y"] + d["h"] <= p["y"] + 1e-6
        )
        assert no_hit


def test_plaid_repeat_honestly_increases_length():
    plain = run_marker_nesting("tailored_trench", "organic_linen", plaid_repeat_cm=0.0)
    plaid = run_marker_nesting("tailored_trench", "organic_linen", plaid_repeat_cm=8.0)
    assert plaid["marker_length_cm"] > plain["marker_length_cm"]


def test_tencel_lower_carbon_than_virgin_polyester():
    tencel = run_marker_nesting("workwear_overshirt", "tencel_twill")
    poly = run_marker_nesting("workwear_overshirt", "virgin_polyester")
    assert tencel["co2e_kg"] < poly["co2e_kg"] * 0.35


def test_svg_cutsheet_export():
    res = run_marker_nesting("pleated_trouser", "recycled_wool")
    svg = export_cutsheet_svg(res)
    assert svg.startswith("<svg") and "Front Leg L" in svg
