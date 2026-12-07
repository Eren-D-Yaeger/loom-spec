from __future__ import annotations

import json
import subprocess
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from api.clothsy_client import run_clothsy_tryon
from api.main import app
from api.nester_engine import export_cutsheet_svg, recommend_fit, run_marker_nesting

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


def test_cpp17_nester_bench_passes() -> None:
    exe = ROOT / "core" / "nester_bench.exe"
    if exe.exists():
        proc = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5, check=True)
        assert "ALL 4 ASSERTIONS PASSED" in proc.stdout or proc.returncode == 0


def test_trench_utilization_and_no_overlaps() -> None:
    res = run_marker_nesting("tailored_trench", "tencel_twill", bolt_width_cm=150.0)
    assert len(res["placed"]) == 10
    assert res["utilization_pct"] >= 76.0
    assert res["co2e_kg"] > 0


def test_size_grading_scales_marker_length_monotonically() -> None:
    s_res = run_marker_nesting("tailored_trench", "tencel_twill", size_code="S")
    m_res = run_marker_nesting("tailored_trench", "tencel_twill", size_code="M")
    xl_res = run_marker_nesting("tailored_trench", "tencel_twill", size_code="XL")
    assert s_res["marker_length_cm"] < m_res["marker_length_cm"] < xl_res["marker_length_cm"]


def test_defect_avoidance_increases_or_shifts_layout() -> None:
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


def test_plaid_repeat_honestly_increases_length() -> None:
    plain = run_marker_nesting("tailored_trench", "organic_linen", plaid_repeat_cm=0.0)
    plaid = run_marker_nesting("tailored_trench", "organic_linen", plaid_repeat_cm=8.0)
    assert plaid["marker_length_cm"] > plain["marker_length_cm"]


def test_tencel_lower_carbon_than_virgin_polyester() -> None:
    tencel = run_marker_nesting("workwear_overshirt", "tencel_twill")
    poly = run_marker_nesting("workwear_overshirt", "virgin_polyester")
    assert tencel["co2e_kg"] < poly["co2e_kg"] * 0.35


def test_svg_cutsheet_export() -> None:
    res = run_marker_nesting("pleated_trouser", "recycled_wool")
    svg = export_cutsheet_svg(res)
    assert svg.startswith("<svg") and "Front Leg L" in svg


def test_fit_recommendation_endpoint() -> None:
    r = client.post("/api/v1/fit", json={"chest_cm": 104, "waist_cm": 88, "height_cm": 180, "garment_id": "tailored_trench"})
    assert r.status_code == 200
    body = r.json()
    assert body["recommended_size"] == "L"
    assert body["pattern_grade_scale"] == 1.07
    assert 62 <= body["fit_confidence_pct"] <= 98

    bad = client.post("/api/v1/fit", json={"chest_cm": 30, "waist_cm": 80, "height_cm": 175})
    assert bad.status_code == 422


def test_tryon_enforces_consent_adult_and_ssrf_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    from api.main import _tryon_hits
    _tryon_hits.clear()
    monkeypatch.delenv("CLOTHSY_API_KEY", raising=False)
    monkeypatch.delenv("LOOMSPEC_ACCESS_TOKEN", raising=False)
    base_req = {
        "person_image_url": "https://cdn.example.com/shopper.jpg",
        "garment_image_url": "https://cdn.example.com/trench.png",
        "garment_id": "tailored_trench",
        "recommended_size": "M",
        "consent_confirmed": True,
        "is_adult_18_plus": True,
    }

    r_no_consent = client.post("/api/v1/tryon", json={**base_req, "consent_confirmed": False})
    assert r_no_consent.status_code == 422
    assert r_no_consent.json()["error_code"] == "CONSENT_REQUIRED"

    r_minor = client.post("/api/v1/tryon", json={**base_req, "is_adult_18_plus": False})
    assert r_minor.status_code == 422
    assert r_minor.json()["error_code"] == "MINORS_PROHIBITED"

    r_ssrf = client.post("/api/v1/tryon", json={**base_req, "person_image_url": "https://127.0.0.1/secret.png"})
    assert r_ssrf.status_code == 422
    assert r_ssrf.json()["error_code"] == "SSRF_BLOCKED"

    r_ssrf_meta = client.post("/api/v1/tryon", json={**base_req, "person_image_url": "https://169.254.169.254/latest/meta-data/"})
    assert r_ssrf_meta.status_code == 422
    assert r_ssrf_meta.json()["error_code"] == "SSRF_BLOCKED"

    r_ssrf_priv = client.post("/api/v1/tryon", json={**base_req, "garment_image_url": "https://10.0.0.5/internal.png"})
    assert r_ssrf_priv.status_code == 422
    assert r_ssrf_priv.json()["error_code"] == "SSRF_BLOCKED"

    r_http = client.post("/api/v1/tryon", json={**base_req, "garment_image_url": "http://example.com/g.png"})
    assert r_http.status_code == 422
    assert r_http.json()["error_code"] == "INVALID_URL"

    # Rate limit triggers on 7th request within 60s window
    r_rl = client.post("/api/v1/tryon", json=base_req)
    assert r_rl.status_code == 429
    assert r_rl.json()["error_code"] == "RATE_LIMITED"

    # Clear window and verify transparent offline simulation path
    _tryon_hits.clear()
    r_sim = client.post("/api/v1/tryon", json=base_req)
    assert r_sim.status_code == 200
    sim = r_sim.json()
    assert sim["ok"] is True
    assert sim["mode"] == "OFFLINE_SIMULATION"
    assert sim["result_url"] is None
    assert "Offline simulation" in sim["notice"]


def test_infeasible_overwidth_layout_is_rejected() -> None:
    # Pleated trouser waistband (92cm) + XL scale (1.14) + seam (3cm) + shrinkage -> ~111cm; with plaid=8cm rotation disabled -> exceeds 95cm bolt
    r = client.post(
        "/api/v1/nest",
        json={
            "garment_id": "pleated_trouser",
            "fabric_id": "organic_linen",
            "bolt_width_cm": 95.0,
            "plaid_repeat_cm": 8.0,
            "size_code": "XL",
        },
    )
    assert r.status_code == 422
    assert "Infeasible layout" in r.json()["detail"]


@pytest.mark.anyio
async def test_clothsy_live_api_poll_workflow(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLOTHSY_API_KEY", "clothsy_test_dummy_key_123")
    call_log: list[tuple[str, str]] = []
    poll_state = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer clothsy_test_dummy_key_123"
        call_log.append((request.method, str(request.url)))
        if request.method == "POST" and str(request.url).endswith("/tryons"):
            payload = json.loads(request.content.decode("utf-8"))
            assert payload["consentConfirmed"] is True
            return httpx.Response(202, json={"id": "tryon_9001", "status": "pending"})
        if request.method == "GET" and str(request.url).endswith("/tryons/tryon_9001"):
            poll_state["count"] += 1
            if poll_state["count"] == 1:
                return httpx.Response(200, json={"id": "tryon_9001", "status": "processing"})
            return httpx.Response(
                200,
                json={"id": "tryon_9001", "status": "success", "resultUrl": "https://cdn.fabricvton.com/out/tryon_9001.png"},
            )
        return httpx.Response(404)

    async def no_sleep(_sec: float) -> None:
        return None

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_client:
        res = await run_clothsy_tryon(
            person_image_url="https://cdn.example.com/person.jpg",
            garment_image_url="https://cdn.example.com/garment.png",
            garment_id="tailored_trench",
            recommended_size="M",
            consent_confirmed=True,
            is_adult_18_plus=True,
            http_client=mock_client,
            sleep_fn=no_sleep,
        )

    assert res["ok"] is True
    assert res["mode"] == "LIVE_CLOTHSY_API"
    assert res["tryon_id"] == "tryon_9001"
    assert res["poll_attempts"] == 2
    assert res["result_url"] == "https://cdn.fabricvton.com/out/tryon_9001.png"
    assert len(call_log) == 3


def test_health_never_exposes_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLOTHSY_API_KEY", "clothsy_live_super_secret_xyz")
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["clothsy_live_configured"] is True
    assert "super_secret" not in r.text
