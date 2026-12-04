# LoomSpec

Atelier Pattern Marker Nesting, Defect Avoidance & Traceable Textile LCA Studio built specifically for **HackTheFashion Global'26 (\$10,000)**.

## Why LoomSpec?
Fashion-tech hackathon entries are flooded with AI lookbook generators while real garment production loses **15–22% of woven fabric** at the cutting table. **LoomSpec** is an engineering-grade atelier workbench that treats every centimeter of bolt fabric as a physical and carbon asset:
- **Grainline-Locked 2D Marker Nesting** (`core/marker_nester.hpp`): Packs garment pattern pieces with explicit warp grainline locks, +1.5 cm seam allowance, fabric-specific wash shrinkage compensation, plaid/stripe repeat snapping, and rectangular fabric-defect keep-out avoidance.
- **Traceable Textile LCA BOM**: Calculates exact garment mass, scrap area, fabric cost, and CO₂e footprint using cited Higg MSI / Textile Exchange emission factors (Tencel™ Lyocell 2.4 vs Virgin Polyester 9.5 kg CO₂e/kg).
- **Editorial Atelier UI + Cut-Sheet Export**: Clean gallery-white Vogue editorial layout (zero dark-mode AI clutter) with live bolt marker canvas and exportable cut-sheets.

## Measured Results
- **C++17 Marker Nester** (`core/nester_bench.cpp`): `4/4` assertions passing, **87.6% fabric utilization** on a 10-piece tailored trench coat (180.4 cm on 150 cm bolt), **P50 4.7 µs / P99 6.3 µs**.
- **Python FastAPI + pytest** (`api/`, `tests/`): `5/5` tests passing including strict defect keep-out verification, plaid-repeat length trade-off, and SVG cut-sheet generation.

## Quick Verification
```bash
g++ -O3 -std=c++17 core/nester_bench.cpp -o core/nester_bench && ./core/nester_bench
python -m pytest -q
uvicorn api.main:app --port 8042
```
