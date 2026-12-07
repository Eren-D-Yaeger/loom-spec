# LoomSpec — Clothsy AI Try-On + Fit-to-Pattern Sustainable Atelier

Built for **HackTheFashion Global'26 (\$10,000 Cash)** — Track: **Try-On Shopping Experience & Fashion for All**.

## End-to-End Shopper & Atelier Value

Online apparel suffers from two coupled waste loops: shoppers guess sizes (driving ~30% fit returns) and garment cutting tables lose **15–22% of woven fabric** to unoptimized marker layouts. **LoomSpec** goes beyond a thin single-call try-on wrapper by connecting three verified stages in one experience:

1. **Anthropometric Fit & Size Grader (`POST /api/v1/fit`)**: Maps chest, waist, and height measurements to graded pattern sizes (`S / M / L / XL`), ease allowance, sleeve adjustment, and return-risk band (`LOW / MODERATE / HIGH`).
2. **Server-Side Clothsy AI Virtual Try-On (`POST /api/v1/tryon`)**:
   - Calls the official **Clothsy AI (FabricVTON)** Developer API (`POST https://api.clothsyai.fabricvton.com/api/v1/tryons` → poll `GET /tryons/{id}`) strictly from the FastAPI server using `os.environ["CLOTHSY_API_KEY"]` — **the key is never shipped to browser code or committed to git**.
   - Enforces mandatory **photo-owner consent** (`consent_confirmed=true`), **18+ adult-only gate** (`is_adult_18_plus=true`), and **public HTTPS SSRF validation** (blocking `localhost` and private IP ranges).
   - Reports exact end-to-end `latency_ms` and `poll_attempts`. When `CLOTHSY_API_KEY` is unset (e.g., on GitHub Pages static preview), clearly displays **`OFFLINE_SIMULATION (Not live Clothsy AI output)`**.
3. **Made-to-Fit 2D Marker Nesting & Traceable Textile LCA (`core/marker_nester.hpp` + `POST /api/v1/nest` + `/export-svg`)**:
   - Scales pattern pieces by the shopper's recommended size grade (`0.93x`–`1.14x`) and packs them on the fabric bolt with warp grainline locks, +1.5 cm seam allowance, wash shrinkage compensation, plaid-repeat snapping, and roll defect keep-out avoidance.
   - Computes garment fabric mass, scrap area, cost, and CO₂e footprint using cited Higg MSI / Textile Exchange emission factors (Tencel™ Lyocell 2.4 vs Virgin Polyester 9.5 kg CO₂e/kg) and exports a production SVG cut-sheet.

## Architecture

```
Shopper Browser (Atelier UI)
   │ 1. Measurements + Garment + Consent/18+ Gate
   ▼
FastAPI Server (api/main.py)
   ├── POST /api/v1/fit   ──▶ Anthropometric Size Grader (S/M/L/XL + return-risk)
   ├── POST /api/v1/tryon ──▶ api/clothsy_client.py ──(Bearer CLOTHSY_API_KEY)──▶ Clothsy AI API
   └── POST /api/v1/nest  ──▶ Grainline-Locked Marker Nester (C++17 / Python) + Higg MSI LCA + SVG
```

## Quickstart & Verification

```bash
# 1. Run C++17 marker nester benchmark
g++ -O3 -std=c++17 core/nester_bench.cpp -o core/nester_bench && ./core/nester_bench

# 2. Run full Python + FastAPI + Clothsy API mock-poll + SSRF/Consent test suite
python -m pytest tests -v

# 3. Run local server (set CLOTHSY_API_KEY for live Clothsy AI try-on)
export CLOTHSY_API_KEY="clothsy_live_..."
uvicorn api.main:app --host 127.0.0.1 --port 8042
```

## Responsible Image Policy & Honest Disclosure

- **Consent, Minors & URL Trust Boundary**: Both UI and backend enforce explicit photo-owner consent and 18+ adult confirmation before submitting any try-on request (`422 CONSENT_REQUIRED` / `422 MINORS_PROHIBITED`). LoomSpec validates `https://` syntax and blocks literal private/loopback/link-local IPs, and supports an optional `CLOTHSY_ALLOWED_IMAGE_HOSTS` CDN allowlist; because image URLs are forwarded to Clothsy's remote fetcher rather than fetched locally, DNS/redirect SSRF enforcement on outbound image fetches relies on Clothsy's fetcher or the host allowlist.
- **Offline Simulation Transparency**: Static GitHub Pages and local runs without `CLOTHSY_API_KEY` execute in `OFFLINE_SIMULATION` mode and never fabricate live Clothsy AI try-on images.
- **Benchmark Scope**: The C++17 P50 4.7 µs latency applies to the local 2D marker nester; live Clothsy AI virtual try-on latency is measured and reported separately per request via `latency_ms` and `poll_attempts`.
- **AI Assistance Disclosure**: Built with AI-assisted engineering; all C++17 benchmarks, FastAPI endpoints, SSRF/consent guards, and Clothsy API polling tests were executed and verified locally.
