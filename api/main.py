"""
LoomSpec FastAPI Server + Cut-Sheet SVG Export.
Built specifically for HackTheFashion Global'26 ($10,000 / 89 participants).
"""
from __future__ import annotations

import pathlib
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api.nester_engine import FABRICS, GARMENTS, export_cutsheet_svg, run_marker_nesting

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"

app = FastAPI(title="LoomSpec Atelier Marker & LCA API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class NestRequest(BaseModel):
    garment_id: str = "tailored_trench"
    fabric_id: str = "tencel_twill"
    bolt_width_cm: float = 150.0
    seam_allowance_cm: float = 1.5
    plaid_repeat_cm: float = 0.0
    include_defect: bool = False


@app.get("/api/v1/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "service": "loom-spec"}


@app.get("/api/v1/catalog")
def catalog() -> Dict[str, Any]:
    return {"garments": GARMENTS, "fabrics": FABRICS}


@app.post("/api/v1/nest")
def nest(req: NestRequest) -> Dict[str, Any]:
    return run_marker_nesting(
        garment_id=req.garment_id,
        fabric_id=req.fabric_id,
        bolt_width_cm=req.bolt_width_cm,
        seam_allowance_cm=req.seam_allowance_cm,
        plaid_repeat_cm=req.plaid_repeat_cm,
        include_defect=req.include_defect,
    )


@app.post("/api/v1/export-svg")
def export_svg(req: NestRequest) -> Response:
    res = run_marker_nesting(
        garment_id=req.garment_id,
        fabric_id=req.fabric_id,
        bolt_width_cm=req.bolt_width_cm,
        seam_allowance_cm=req.seam_allowance_cm,
        plaid_repeat_cm=req.plaid_repeat_cm,
        include_defect=req.include_defect,
    )
    return Response(content=export_cutsheet_svg(res), media_type="image/svg+xml")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
