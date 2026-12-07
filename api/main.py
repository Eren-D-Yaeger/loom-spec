"""
LoomSpec FastAPI Server: Clothsy AI Virtual Try-On + Fit Grader + Cut-Sheet SVG Export.
Built specifically for HackTheFashion Global'26 ($10,000).
"""
from __future__ import annotations

import asyncio
import os
import pathlib
import time
from collections import deque
from typing import Any, Deque, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api.clothsy_client import (
    TryOnValidationError,
    is_clothsy_configured,
    run_clothsy_tryon,
)
from api.nester_engine import (
    FABRICS,
    GARMENTS,
    SIZE_GRADES,
    export_cutsheet_svg,
    recommend_fit,
    run_marker_nesting,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"

TRYON_CONCURRENCY = asyncio.Semaphore(2)
TRYON_RATE_WINDOW_SEC = 60.0
TRYON_MAX_PER_WINDOW = 6
_tryon_hits: Dict[str, Deque[float]] = {}

app = FastAPI(title="LoomSpec Try-On & Atelier Marker API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class NestRequest(BaseModel):
    garment_id: str = "tailored_trench"
    fabric_id: str = "tencel_twill"
    bolt_width_cm: float = Field(default=150.0, ge=90.0, le=240.0)
    seam_allowance_cm: float = Field(default=1.5, ge=0.0, le=5.0)
    plaid_repeat_cm: float = Field(default=0.0, ge=0.0, le=30.0)
    include_defect: bool = False
    size_code: str = "M"


class FitRequest(BaseModel):
    chest_cm: float = Field(default=96.0, ge=65.0, le=145.0)
    waist_cm: float = Field(default=80.0, ge=50.0, le=135.0)
    height_cm: float = Field(default=174.0, ge=135.0, le=215.0)
    garment_id: str = "tailored_trench"


class TryOnRequest(BaseModel):
    person_image_url: str
    garment_image_url: str
    garment_id: str = "tailored_trench"
    recommended_size: str = "M"
    consent_confirmed: bool = False
    is_adult_18_plus: bool = False


@app.get("/api/v1/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "loom-spec",
        "version": "2.0.0",
        "clothsy_live_configured": is_clothsy_configured(),
        "tryon_mode": "LIVE_CLOTHSY_API" if is_clothsy_configured() else "OFFLINE_SIMULATION",
    }


@app.get("/api/v1/catalog")
def catalog() -> Dict[str, Any]:
    return {"garments": GARMENTS, "fabrics": FABRICS, "sizes": SIZE_GRADES}


@app.post("/api/v1/fit")
def fit_recommendation(req: FitRequest) -> Dict[str, Any]:
    try:
        return recommend_fit(
            chest_cm=req.chest_cm,
            waist_cm=req.waist_cm,
            height_cm=req.height_cm,
            garment_id=req.garment_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _check_tryon_rate_limit(client_key: str) -> bool:
    now = time.monotonic()
    q = _tryon_hits.setdefault(client_key, deque())
    while q and (now - q[0]) > TRYON_RATE_WINDOW_SEC:
        q.popleft()
    if len(q) >= TRYON_MAX_PER_WINDOW:
        return False
    q.append(now)
    return True


@app.post("/api/v1/tryon")
async def tryon(req: TryOnRequest, request: Request) -> JSONResponse:
    expected_token = os.environ.get("LOOMSPEC_ACCESS_TOKEN", "").strip()
    if expected_token:
        provided = request.headers.get("x-loomspec-token", "").strip()
        if provided != expected_token:
            return JSONResponse(status_code=401, content={"ok": False, "error_code": "UNAUTHORIZED", "error": "Missing or invalid X-LoomSpec-Token"})
    client_ip = request.client.host if request.client else "unknown"
    if not _check_tryon_rate_limit(client_ip):
        return JSONResponse(status_code=429, content={"ok": False, "error_code": "RATE_LIMITED", "error": "Try-on rate limit exceeded (max 6/min per client)"})
    async with TRYON_CONCURRENCY:
        try:
            res = await run_clothsy_tryon(
                person_image_url=req.person_image_url,
                garment_image_url=req.garment_image_url,
                garment_id=req.garment_id,
                recommended_size=req.recommended_size,
                consent_confirmed=req.consent_confirmed,
                is_adult_18_plus=req.is_adult_18_plus,
            )
        except TryOnValidationError as exc:
            return JSONResponse(status_code=422, content={"ok": False, "error_code": exc.code, "error": str(exc)})
    status_code = 200 if res.get("ok") else 502
    return JSONResponse(status_code=status_code, content=res)


@app.post("/api/v1/nest")
def nest(req: NestRequest) -> Dict[str, Any]:
    try:
        return run_marker_nesting(
            garment_id=req.garment_id,
            fabric_id=req.fabric_id,
            bolt_width_cm=req.bolt_width_cm,
            seam_allowance_cm=req.seam_allowance_cm,
            plaid_repeat_cm=req.plaid_repeat_cm,
            include_defect=req.include_defect,
            size_code=req.size_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/export-svg")
def export_svg(req: NestRequest) -> Response:
    try:
        res = run_marker_nesting(
            garment_id=req.garment_id,
            fabric_id=req.fabric_id,
            bolt_width_cm=req.bolt_width_cm,
            seam_allowance_cm=req.seam_allowance_cm,
            plaid_repeat_cm=req.plaid_repeat_cm,
            include_defect=req.include_defect,
            size_code=req.size_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(content=export_cutsheet_svg(res), media_type="image/svg+xml")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
