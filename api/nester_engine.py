"""
LoomSpec Garment Marker Nesting & Traceable Textile LCA Engine.
Built specifically for HackTheFashion Global'26 ($10,000 / 89 participants).
"""
from __future__ import annotations

from typing import Any, Dict, List

FABRICS: Dict[str, Dict[str, Any]] = {
    "tencel_twill": {
        "name": "Tencel™ Lyocell Twill (220 GSM)",
        "gsm": 220.0,
        "co2_per_kg": 2.4,
        "price_per_m": 18.5,
        "shrinkage_pct": 2.5,
        "source_ref": "Higg MSI v3.8 · Closed-loop lyocell",
    },
    "organic_linen": {
        "name": "Belgian Organic Linen (245 GSM)",
        "gsm": 245.0,
        "co2_per_kg": 3.1,
        "price_per_m": 22.0,
        "shrinkage_pct": 3.2,
        "source_ref": "Textile Exchange LCA 2024 · European flax",
    },
    "recycled_wool": {
        "name": "GRS Recycled Melton Wool (340 GSM)",
        "gsm": 340.0,
        "co2_per_kg": 5.1,
        "price_per_m": 28.0,
        "shrinkage_pct": 2.0,
        "source_ref": "DEFRA / Higg MSI · Mechanically recycled wool",
    },
    "virgin_polyester": {
        "name": "Virgin Polyester Gabardine (230 GSM · Baseline)",
        "gsm": 230.0,
        "co2_per_kg": 9.5,
        "price_per_m": 10.5,
        "shrinkage_pct": 1.0,
        "source_ref": "Higg MSI v3.8 · Petrochemical virgin filament",
    },
}

GARMENTS: Dict[str, Dict[str, Any]] = {
    "tailored_trench": {
        "name": "Tailored Double-Breasted Trench Coat (Size M)",
        "pieces": [
            {"name": "Front Left Bodice", "w": 42, "h": 86, "rot": False},
            {"name": "Front Right Bodice", "w": 42, "h": 86, "rot": False},
            {"name": "Back Panel", "w": 52, "h": 88, "rot": False},
            {"name": "Left Sleeve", "w": 34, "h": 62, "rot": False},
            {"name": "Right Sleeve", "w": 34, "h": 62, "rot": False},
            {"name": "Collar Stand", "w": 44, "h": 14, "rot": True},
            {"name": "Welt Pocket L", "w": 18, "h": 22, "rot": True},
            {"name": "Welt Pocket R", "w": 18, "h": 22, "rot": True},
            {"name": "Front Facing L", "w": 14, "h": 82, "rot": False},
            {"name": "Front Facing R", "w": 14, "h": 82, "rot": False},
        ],
    },
    "workwear_overshirt": {
        "name": "Boxy Selvedge Workwear Overshirt (Size L)",
        "pieces": [
            {"name": "Front Left", "w": 34, "h": 74, "rot": False},
            {"name": "Front Right", "w": 34, "h": 74, "rot": False},
            {"name": "Back Body", "w": 58, "h": 76, "rot": False},
            {"name": "Sleeve L", "w": 32, "h": 60, "rot": False},
            {"name": "Sleeve R", "w": 32, "h": 60, "rot": False},
            {"name": "Back Yoke", "w": 50, "h": 18, "rot": True},
            {"name": "Chest Pocket L", "w": 16, "h": 19, "rot": True},
            {"name": "Chest Pocket R", "w": 16, "h": 19, "rot": True},
        ],
    },
    "pleated_trouser": {
        "name": "Wide-Leg Pleated Atelier Trouser (Size 32)",
        "pieces": [
            {"name": "Front Leg L", "w": 36, "h": 106, "rot": False},
            {"name": "Front Leg R", "w": 36, "h": 106, "rot": False},
            {"name": "Back Leg L", "w": 41, "h": 108, "rot": False},
            {"name": "Back Leg R", "w": 41, "h": 108, "rot": False},
            {"name": "Waistband", "w": 92, "h": 11, "rot": True},
            {"name": "Pocket Bag L", "w": 22, "h": 30, "rot": True},
            {"name": "Pocket Bag R", "w": 22, "h": 30, "rot": True},
        ],
    },
}


SIZE_GRADES: Dict[str, Dict[str, Any]] = {
    "S": {"scale": 0.93, "chest_cm": (84.0, 92.0), "waist_cm": (68.0, 76.0), "label": "Small (EU 46 / US 36)"},
    "M": {"scale": 1.00, "chest_cm": (92.0, 100.0), "waist_cm": (76.0, 84.0), "label": "Medium (EU 48-50 / US 38-40)"},
    "L": {"scale": 1.07, "chest_cm": (100.0, 108.0), "waist_cm": (84.0, 92.0), "label": "Large (EU 52 / US 42)"},
    "XL": {"scale": 1.14, "chest_cm": (108.0, 118.0), "waist_cm": (92.0, 104.0), "label": "Extra Large (EU 54-56 / US 44)"},
}


def recommend_fit(chest_cm: float, waist_cm: float, height_cm: float, garment_id: str = "tailored_trench") -> Dict[str, Any]:
    """Deterministic anthropometric size grader linking shopper measurements to pattern grading."""
    if not (65.0 <= chest_cm <= 145.0) or not (50.0 <= waist_cm <= 135.0) or not (135.0 <= height_cm <= 215.0):
        raise ValueError("Measurements out of supported anthropometric range")
    garment = GARMENTS.get(garment_id, GARMENTS["tailored_trench"])
    best_size = "M"
    best_dist = 1e9
    for sz, spec in SIZE_GRADES.items():
        c_mid = 0.5 * (spec["chest_cm"][0] + spec["chest_cm"][1])
        w_mid = 0.5 * (spec["waist_cm"][0] + spec["waist_cm"][1])
        dist = abs(chest_cm - c_mid) * 1.2 + abs(waist_cm - w_mid)
        if dist < best_dist:
            best_dist = dist
            best_size = sz
    spec = SIZE_GRADES[best_size]
    c_mid = 0.5 * (spec["chest_cm"][0] + spec["chest_cm"][1])
    ease_cm = round((c_mid + 8.0) - chest_cm, 1)
    confidence_pct = max(62, min(98, int(round(98 - best_dist * 1.8))))
    return_risk = "LOW" if confidence_pct >= 85 else ("MODERATE" if confidence_pct >= 74 else "HIGH")
    return {
        "garment_id": garment_id,
        "garment_name": garment["name"],
        "recommended_size": best_size,
        "size_label": spec["label"],
        "pattern_grade_scale": spec["scale"],
        "estimated_ease_cm": ease_cm,
        "fit_confidence_pct": confidence_pct,
        "return_risk_band": return_risk,
        "sleeve_adjust_cm": round((height_cm - 172.0) * 0.18, 1),
    }


def _overlaps(x1: float, y1: float, w1: float, h1: float, x2: float, y2: float, w2: float, h2: float) -> bool:
    return not (x1 + w1 <= x2 + 1e-6 or x2 + w2 <= x1 + 1e-6 or y1 + h1 <= y2 + 1e-6 or y2 + h2 <= y1 + 1e-6)


def run_marker_nesting(
    garment_id: str = "tailored_trench",
    fabric_id: str = "tencel_twill",
    bolt_width_cm: float = 150.0,
    seam_allowance_cm: float = 1.5,
    plaid_repeat_cm: float = 0.0,
    include_defect: bool = False,
    size_code: str = "M",
) -> Dict[str, Any]:
    if not (90.0 <= bolt_width_cm <= 240.0):
        raise ValueError("bolt_width_cm must be within 90..240 cm")
    if not (0.0 <= seam_allowance_cm <= 5.0):
        raise ValueError("seam_allowance_cm must be within 0..5 cm")
    if not (0.0 <= plaid_repeat_cm <= 30.0):
        raise ValueError("plaid_repeat_cm must be within 0..30 cm")
    garment = GARMENTS.get(garment_id, GARMENTS["tailored_trench"])
    fabric = FABRICS.get(fabric_id, FABRICS["tencel_twill"])
    grade = SIZE_GRADES.get(size_code.upper(), SIZE_GRADES["M"])
    grade_scale = grade["scale"]
    shrink_mult = 1.0 + fabric["shrinkage_pct"] / 100.0
    defects = [{"x": 22.0, "y": 12.0, "w": 34.0, "h": 26.0}] if include_defect else []

    prep = []
    for p in garment["pieces"]:
        w = (p["w"] * grade_scale + 2.0 * seam_allowance_cm) * shrink_mult
        h = (p["h"] * grade_scale + 2.0 * seam_allowance_cm) * shrink_mult
        if plaid_repeat_cm > 0.0:
            # Plaid/stripe matching snaps height up to repeat grid (honest utilization penalty)
            h = (int(h // plaid_repeat_cm) + 1) * plaid_repeat_cm
        prep.append({"name": p["name"], "w": w, "h": h, "rot": p["rot"] and plaid_repeat_cm == 0.0})

    prep.sort(key=lambda x: x["w"] * x["h"], reverse=True)

    placed: List[Dict[str, Any]] = []
    max_y = 0.0
    used_cm2 = 0.0

    for p in prep:
        cand_y = sorted({0.0, *[pl["y"] + pl["h"] for pl in placed], *[d["y"] + d["h"] for d in defects]})
        cand_x = sorted({0.0, *[pl["x"] + pl["w"] for pl in placed], *[d["x"] + d["w"] for d in defects]})
        best = None
        best_score = 1e18
        for o in range(2 if p["rot"] else 1):
            pw, ph = (p["w"], p["h"]) if o == 0 else (p["h"], p["w"])
            if pw > bolt_width_cm + 1e-6:
                continue
            for y in cand_y:
                for x in cand_x:
                    if x + pw > bolt_width_cm + 1e-6:
                        continue
                    if any(_overlaps(x, y, pw, ph, pl["x"], pl["y"], pl["w"], pl["h"]) for pl in placed):
                        continue
                    if any(_overlaps(x, y, pw, ph, d["x"], d["y"], d["w"], d["h"]) for d in defects):
                        continue
                    score = (y + ph) * 1000.0 + x
                    if score < best_score:
                        best_score = score
                        best = {"name": p["name"], "x": round(x, 2), "y": round(y, 2), "w": round(pw, 2), "h": round(ph, 2), "rotated": o == 1}
        if best is None:
            raise ValueError(
                f"Infeasible layout: piece '{p['name']}' ({p['w']:.1f}x{p['h']:.1f} cm) does not fit usable bolt width {bolt_width_cm:.1f} cm"
            )
        placed.append(best)
        max_y = max(max_y, best["y"] + best["h"])
        used_cm2 += best["w"] * best["h"]

    piece_m2 = used_cm2 / 10000.0
    bolt_m2 = (bolt_width_cm * max_y) / 10000.0
    util = (piece_m2 / bolt_m2 * 100.0) if bolt_m2 > 0 else 0.0
    scrap_m2 = max(0.0, bolt_m2 - piece_m2)
    mass_kg = bolt_m2 * (fabric["gsm"] / 1000.0)
    co2_kg = mass_kg * fabric["co2_per_kg"]
    cost_usd = (max_y / 100.0) * fabric["price_per_m"]

    return {
        "garment_id": garment_id,
        "garment_name": garment["name"],
        "size_code": size_code.upper() if size_code.upper() in SIZE_GRADES else "M",
        "grade_scale": grade_scale,
        "fabric_id": fabric_id,
        "fabric_name": fabric["name"],
        "lca_source": fabric["source_ref"],
        "bolt_width_cm": bolt_width_cm,
        "marker_length_cm": round(max_y, 1),
        "marker_length_m": round(max_y / 100.0, 2),
        "utilization_pct": round(util, 1),
        "scrap_area_m2": round(scrap_m2, 3),
        "fabric_mass_kg": round(mass_kg, 3),
        "co2e_kg": round(co2_kg, 2),
        "fabric_cost_usd": round(cost_usd, 2),
        "defects": defects,
        "placed": placed,
    }


def export_cutsheet_svg(res: Dict[str, Any]) -> str:
    scale = 3.0
    w = int(res["bolt_width_cm"] * scale) + 40
    h = int(res["marker_length_cm"] * scale) + 60
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        f'<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<rect x="20" y="30" width="{res["bolt_width_cm"]*scale:.1f}" height="{res["marker_length_cm"]*scale:.1f}" fill="#faf8f5" stroke="#111111" stroke-width="1.5"/>',
        f'<text x="20" y="20" font-family="Georgia,serif" font-size="13" fill="#111">{res["garment_name"]} · {res["utilization_pct"]}% Util · {res["marker_length_m"]}m · {res["co2e_kg"]}kg CO2e</text>',
    ]
    for d in res["defects"]:
        parts.append(
            f'<rect x="{20 + d["x"]*scale:.1f}" y="{30 + d["y"]*scale:.1f}" width="{d["w"]*scale:.1f}" height="{d["h"]*scale:.1f}" fill="#fee2e2" stroke="#dc2626" stroke-dasharray="4,3"/>'
        )
    for p in res["placed"]:
        rx, ry, rw, rh = 20 + p["x"] * scale, 30 + p["y"] * scale, p["w"] * scale, p["h"] * scale
        parts.append(f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="#f3f4f6" stroke="#111111" stroke-width="1.2"/>')
        parts.append(f'<text x="{rx+6:.1f}" y="{ry+16:.1f}" font-family="monospace" font-size="9" fill="#111">{p["name"]}</text>')
    parts.append("</svg>")
    return "\n".join(parts)
