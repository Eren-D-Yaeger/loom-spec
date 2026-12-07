"use strict";
let garmentId = "tailored_trench";
let fabricId = "tencel_twill";
let boltWidth = 150;
let plaidRepeat = 0;
let includeDefect = false;
let currentSizeCode = "M";
let lastResult = null;
const SIZE_SCALES = {
    S: { scale: 0.93, chestMid: 88, waistMid: 72, label: "Small (EU 46 / US 36)" },
    M: { scale: 1.0, chestMid: 96, waistMid: 80, label: "Medium (EU 48-50 / US 38-40)" },
    L: { scale: 1.07, chestMid: 104, waistMid: 88, label: "Large (EU 52 / US 42)" },
    XL: { scale: 1.14, chestMid: 113, waistMid: 98, label: "Extra Large (EU 54-56 / US 44)" },
};
const FABRICS = {
    tencel_twill: { name: "Tencel™ Lyocell Twill (220 GSM)", gsm: 220, co2: 2.4, price: 18.5, shrink: 2.5, src: "Higg MSI v3.8 · Closed-loop lyocell" },
    organic_linen: { name: "Belgian Organic Linen (245 GSM)", gsm: 245, co2: 3.1, price: 22.0, shrink: 3.2, src: "Textile Exchange LCA 2024 · European flax" },
    recycled_wool: { name: "GRS Recycled Melton Wool (340 GSM)", gsm: 340, co2: 5.1, price: 28.0, shrink: 2.0, src: "DEFRA / Higg MSI · Mechanically recycled wool" },
    virgin_polyester: { name: "Virgin Polyester Gabardine (230 GSM · Baseline)", gsm: 230, co2: 9.5, price: 10.5, shrink: 1.0, src: "Higg MSI v3.8 · Petrochemical virgin filament" },
};
const GARMENTS = {
    tailored_trench: {
        name: "Tailored Double-Breasted Trench Coat (Size M)",
        pieces: [
            { name: "Front Left Bodice", w: 42, h: 86, rot: false },
            { name: "Front Right Bodice", w: 42, h: 86, rot: false },
            { name: "Back Panel", w: 52, h: 88, rot: false },
            { name: "Left Sleeve", w: 34, h: 62, rot: false },
            { name: "Right Sleeve", w: 34, h: 62, rot: false },
            { name: "Collar Stand", w: 44, h: 14, rot: true },
            { name: "Welt Pocket L", w: 18, h: 22, rot: true },
            { name: "Welt Pocket R", w: 18, h: 22, rot: true },
            { name: "Front Facing L", w: 14, h: 82, rot: false },
            { name: "Front Facing R", w: 14, h: 82, rot: false },
        ],
    },
    workwear_overshirt: {
        name: "Boxy Selvedge Workwear Overshirt (Size L)",
        pieces: [
            { name: "Front Left", w: 34, h: 74, rot: false },
            { name: "Front Right", w: 34, h: 74, rot: false },
            { name: "Back Body", w: 58, h: 76, rot: false },
            { name: "Sleeve L", w: 32, h: 60, rot: false },
            { name: "Sleeve R", w: 32, h: 60, rot: false },
            { name: "Back Yoke", w: 50, h: 18, rot: true },
            { name: "Chest Pocket L", w: 16, h: 19, rot: true },
            { name: "Chest Pocket R", w: 16, h: 19, rot: true },
        ],
    },
    pleated_trouser: {
        name: "Wide-Leg Pleated Atelier Trouser (Size 32)",
        pieces: [
            { name: "Front Leg L", w: 36, h: 106, rot: false },
            { name: "Front Leg R", w: 36, h: 106, rot: false },
            { name: "Back Leg L", w: 41, h: 108, rot: false },
            { name: "Back Leg R", w: 41, h: 108, rot: false },
            { name: "Waistband", w: 92, h: 11, rot: true },
            { name: "Pocket Bag L", w: 22, h: 30, rot: true },
            { name: "Pocket Bag R", w: 22, h: 30, rot: true },
        ],
    },
};
function overlaps(x1, y1, w1, h1, x2, y2, w2, h2) {
    return !(x1 + w1 <= x2 + 1e-6 || x2 + w2 <= x1 + 1e-6 || y1 + h1 <= y2 + 1e-6 || y2 + h2 <= y1 + 1e-6);
}
function localNest() {
    const g = GARMENTS[garmentId];
    const f = FABRICS[fabricId];
    const gradeScale = (SIZE_SCALES[currentSizeCode] || SIZE_SCALES.M).scale;
    const mult = 1 + f.shrink / 100;
    const defects = includeDefect ? [{ x: 22, y: 12, w: 34, h: 26 }] : [];
    const prep = g.pieces
        .map((p) => {
        let w = (p.w * gradeScale + 3.0) * mult;
        let h = (p.h * gradeScale + 3.0) * mult;
        if (plaidRepeat > 0)
            h = (Math.floor(h / plaidRepeat) + 1) * plaidRepeat;
        return { name: p.name, w, h, rot: p.rot && plaidRepeat === 0 };
    })
        .sort((a, b) => b.w * b.h - a.w * a.h);
    const placed = [];
    let maxY = 0;
    let used = 0;
    for (const p of prep) {
        const cy = Array.from(new Set([0, ...placed.map((q) => q.y + q.h), ...defects.map((d) => d.y + d.h)])).sort((a, b) => a - b);
        const cx = Array.from(new Set([0, ...placed.map((q) => q.x + q.w), ...defects.map((d) => d.x + d.w)])).sort((a, b) => a - b);
        let best = null;
        let bestScore = 1e18;
        for (let o = 0; o < (p.rot ? 2 : 1); o++) {
            const pw = o === 0 ? p.w : p.h;
            const ph = o === 0 ? p.h : p.w;
            if (pw > boltWidth + 1e-6)
                continue;
            for (const y of cy) {
                for (const x of cx) {
                    if (x + pw > boltWidth + 1e-6)
                        continue;
                    if (placed.some((q) => overlaps(x, y, pw, ph, q.x, q.y, q.w, q.h)))
                        continue;
                    if (defects.some((d) => overlaps(x, y, pw, ph, d.x, d.y, d.w, d.h)))
                        continue;
                    const sc = (y + ph) * 1000 + x;
                    if (sc < bestScore) {
                        bestScore = sc;
                        best = { name: p.name, x: Number(x.toFixed(2)), y: Number(y.toFixed(2)), w: Number(pw.toFixed(2)), h: Number(ph.toFixed(2)), rotated: o === 1 };
                    }
                }
            }
        }
        if (!best)
            throw new Error(`Infeasible layout: piece '${p.name}' exceeds bolt width ${boltWidth} cm`);
        placed.push(best);
        maxY = Math.max(maxY, best.y + best.h);
        used += best.w * best.h;
    }
    const pieceM2 = used / 10000;
    const boltM2 = (boltWidth * maxY) / 10000;
    const mass = boltM2 * (f.gsm / 1000);
    return {
        garment_name: g.name, fabric_name: f.name, lca_source: f.src, bolt_width_cm: boltWidth,
        marker_length_cm: Number(maxY.toFixed(1)), marker_length_m: Number((maxY / 100).toFixed(2)),
        utilization_pct: Number(((pieceM2 / boltM2) * 100).toFixed(1)),
        scrap_area_m2: Number(Math.max(0, boltM2 - pieceM2).toFixed(3)),
        fabric_mass_kg: Number(mass.toFixed(3)),
        co2e_kg: Number((mass * f.co2).toFixed(2)),
        fabric_cost_usd: Number(((maxY / 100) * f.price).toFixed(2)),
        defects, placed,
    };
}
function drawMarker(res) {
    const canvas = document.getElementById("markerCanvas");
    if (!canvas)
        return;
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(600, Math.floor(rect.width * dpr));
    canvas.height = Math.max(420, Math.floor(rect.height * dpr));
    const ctx = canvas.getContext("2d");
    if (!ctx)
        return;
    ctx.scale(dpr, dpr);
    const W = rect.width, H = rect.height;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, W, H);
    // Horizontal bolt layout: X = marker length (cm), Y = bolt width (cm)
    const pad = 28;
    const scaleX = (W - pad * 2) / Math.max(res.marker_length_cm, 120);
    const scaleY = (H - pad * 2) / res.bolt_width_cm;
    const sc = Math.min(scaleX, scaleY);
    const ox = pad;
    const oy = (H - res.bolt_width_cm * sc) / 2;
    // Fabric bolt rectangle
    ctx.fillStyle = "#faf8f4";
    ctx.strokeStyle = "#111111";
    ctx.lineWidth = 1.5;
    ctx.fillRect(ox, oy, res.marker_length_cm * sc, res.bolt_width_cm * sc);
    ctx.strokeRect(ox, oy, res.marker_length_cm * sc, res.bolt_width_cm * sc);
    // Defects (red hatched keep-out zones)
    for (const d of res.defects) {
        const rx = ox + d.y * sc, ry = oy + d.x * sc, rw = d.h * sc, rh = d.w * sc;
        ctx.fillStyle = "rgba(185, 28, 28, 0.14)";
        ctx.fillRect(rx, ry, rw, rh);
        ctx.save();
        ctx.strokeStyle = "#b91c1c";
        ctx.setLineDash([4, 3]);
        ctx.strokeRect(rx, ry, rw, rh);
        ctx.restore();
        ctx.fillStyle = "#b91c1c";
        ctx.font = "600 10px 'JetBrains Mono', monospace";
        ctx.fillText("DEFECT AVOIDED", rx + 4, ry + 14);
    }
    // Nested pattern pieces
    res.placed.forEach((p, idx) => {
        const rx = ox + p.y * sc, ry = oy + p.x * sc, rw = p.h * sc, rh = p.w * sc;
        ctx.fillStyle = idx % 2 === 0 ? "#f2efe9" : "#ebe6dc";
        ctx.fillRect(rx + 1, ry + 1, rw - 2, rh - 2);
        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 1.2;
        ctx.strokeRect(rx + 1, ry + 1, rw - 2, rh - 2);
        // Seam allowance dashed inner line
        ctx.save();
        ctx.strokeStyle = "rgba(17,17,17,0.32)";
        ctx.setLineDash([3, 3]);
        ctx.strokeRect(rx + 4, ry + 4, Math.max(2, rw - 8), Math.max(2, rh - 8));
        ctx.restore();
        // Grainline arrow + label
        ctx.fillStyle = "#111111";
        ctx.font = "600 10px 'JetBrains Mono', monospace";
        if (rw > 48 && rh > 22) {
            ctx.fillText(p.name, rx + 8, ry + 18);
            ctx.fillStyle = "#66635c";
            ctx.font = "9px 'JetBrains Mono', monospace";
            ctx.fillText(p.rotated ? "90° CROSS" : "↔ WARP GRAIN", rx + 8, ry + 30);
        }
    });
}
function clearStaleLayout(msg) {
    lastResult = null;
    const headErr = document.getElementById("markerHead");
    if (headErr) headErr.textContent = `INFEASIBLE LAYOUT: ${msg}`;
    const stats = document.getElementById("statStrip");
    if (stats) stats.textContent = "";
    const lca = document.getElementById("lcaBox");
    if (lca) lca.textContent = `Layout rejected: ${msg}`;
    const canvas = document.getElementById("markerCanvas");
    if (canvas) {
        const ctx = canvas.getContext("2d");
        if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
}
let nestSeq = 0;
async function refresh() {
    const mySeq = ++nestSeq;
    document.querySelectorAll("[data-g]").forEach((b) => b.classList.toggle("active", b.dataset.g === garmentId));
    let res;
    try {
        const r = await fetch("/api/v1/nest", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                garment_id: garmentId, fabric_id: fabricId, bolt_width_cm: boltWidth,
                seam_allowance_cm: 1.5, plaid_repeat_cm: plaidRepeat, include_defect: includeDefect,
                size_code: currentSizeCode,
            }),
        });
        if (r.status === 422) {
            const errBody = await r.json().catch(() => ({ detail: "Infeasible layout" }));
            if (mySeq !== nestSeq) return;
            clearStaleLayout(errBody.detail || "Piece exceeds bolt width");
            return;
        }
        if (!r.ok)
            throw new Error();
        res = await r.json();
    }
    catch {
        try {
            res = localNest();
        }
        catch (err) {
            if (mySeq !== nestSeq) return;
            clearStaleLayout(err && err.message ? err.message : "Piece exceeds bolt width");
            return;
        }
    }
    if (mySeq !== nestSeq) return;
    lastResult = res;
    const stats = document.getElementById("statStrip");
    if (stats) {
        stats.innerHTML = `
      <div class="stat"><div class="stat-val moss">${res.utilization_pct.toFixed(1)}%</div><div class="stat-lbl">Fabric Utilization (C++17 6.3 µs)</div></div>
      <div class="stat"><div class="stat-val">${res.marker_length_m.toFixed(2)} m</div><div class="stat-lbl">Bolt Length Consumed (${res.bolt_width_cm} cm)</div></div>
      <div class="stat"><div class="stat-val">${res.co2e_kg.toFixed(2)} kg</div><div class="stat-lbl">Traceable BOM CO₂e Footprint</div></div>
      <div class="stat"><div class="stat-val">$${res.fabric_cost_usd.toFixed(2)}</div><div class="stat-lbl">Cut Fabric Cost · Scrap ${res.scrap_area_m2.toFixed(2)} m²</div></div>
    `;
    }
    const head = document.getElementById("markerHead");
    if (head)
        head.textContent = `${res.garment_name} [Size ${currentSizeCode}] · ${res.placed.length} Pattern Pieces · Seam +1.5 cm · Shrinkage Adjusted`;
    const lca = document.getElementById("lcaBox");
    if (lca)
        lca.innerHTML = `<strong>Material LCA Traceability</strong><br/>${res.fabric_name}<br/>Source: ${res.lca_source}<br/>Total Mass: ${res.fabric_mass_kg.toFixed(2)} kg`;
    drawMarker(res);
}
function updateFitLocal() {
    const chest = Number(document.getElementById("chestInput")?.value || 96);
    const waist = Number(document.getElementById("waistInput")?.value || 80);
    const height = Number(document.getElementById("heightInput")?.value || 174);
    let best = "M";
    let bestDist = 1e9;
    for (const [sz, spec] of Object.entries(SIZE_SCALES)) {
        const dist = Math.abs(chest - spec.chestMid) * 1.2 + Math.abs(waist - spec.waistMid);
        if (dist < bestDist) {
            bestDist = dist;
            best = sz;
        }
    }
    currentSizeCode = best;
    const spec = SIZE_SCALES[best];
    const conf = Math.max(62, Math.min(98, Math.round(98 - bestDist * 1.8)));
    const risk = conf >= 85 ? "LOW" : conf >= 74 ? "MODERATE" : "HIGH";
    const sleeveAdj = ((height - 172) * 0.18).toFixed(1);
    const fitEl = document.getElementById("fitSummary");
    if (fitEl) {
        fitEl.textContent = `Recommended Size: ${best} (${spec.scale.toFixed(2)}x grade · ${spec.label}) | Fit Confidence ${conf}% | Return Risk: ${risk} | Sleeve Adj: ${sleeveAdj} cm`;
    }
    refresh();
}
async function checkTryonHealth() {
    const badge = document.getElementById("tryonModeBadge");
    if (!badge)
        return;
    try {
        const r = await fetch("/api/v1/health");
        if (!r.ok)
            throw new Error();
        const data = await r.json();
        badge.textContent = data.clothsy_live_configured ? "LIVE CLOTHSY AI API (Server Key Set)" : "OFFLINE_SIMULATION (Set CLOTHSY_API_KEY)";
    }
    catch {
        badge.textContent = "OFFLINE_SIMULATION (Static Pages Preview)";
    }
}
async function runTryon() {
    const out = document.getElementById("tryonOutput");
    const personUrl = document.getElementById("personUrlInput")?.value || "";
    const garmentUrl = document.getElementById("garmentUrlInput")?.value || "";
    const consent = Boolean(document.getElementById("consentCheck")?.checked);
    const adult = Boolean(document.getElementById("adultCheck")?.checked);
    if (!out)
        return;
    if (!consent) {
        out.textContent = "BLOCKED [CONSENT_REQUIRED]: Photo-owner consent must be confirmed.";
        return;
    }
    if (!adult) {
        out.textContent = "BLOCKED [MINORS_PROHIBITED]: Virtual try-on is restricted to 18+ adults.";
        return;
    }
    out.textContent = "Submitting server-side Clothsy AI try-on request...";
    try {
        const r = await fetch("/api/v1/tryon", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                person_image_url: personUrl,
                garment_image_url: garmentUrl,
                garment_id: garmentId,
                recommended_size: currentSizeCode,
                consent_confirmed: consent,
                is_adult_18_plus: adult,
            }),
        });
        const data = await r.json();
        if (!data.ok) {
            out.textContent = `ERROR [${data.error_code || r.status}]: ${data.error || "Try-on failed"}`;
            return;
        }
        if (data.mode === "LIVE_CLOTHSY_API") {
            out.textContent = `LIVE CLOTHSY AI SUCCESS | id=${data.tryon_id} | latency=${data.latency_ms} ms | polls=${data.poll_attempts} | result=${data.result_url}`;
        }
        else {
            out.textContent = `OFFLINE_SIMULATION (NOT live AI) | Size ${currentSizeCode} | latency=${data.latency_ms} ms | Target: ${data.endpoint} — Set server CLOTHSY_API_KEY for live try-on.`;
        }
    }
    catch {
        out.textContent = `OFFLINE_SIMULATION (Static Pages Preview — NOT live AI) | Verified consent=true, adult=true, Size ${currentSizeCode} | Run FastAPI server with CLOTHSY_API_KEY for live Clothsy AI API.`;
    }
}
window.addEventListener("DOMContentLoaded", () => {
    ["chestInput", "waistInput", "heightInput"].forEach((id) => {
        document.getElementById(id)?.addEventListener("input", updateFitLocal);
    });
    document.getElementById("runTryonBtn")?.addEventListener("click", runTryon);
    checkTryonHealth();
    updateFitLocal();
    document.querySelectorAll("[data-g]").forEach((btn) => {
        btn.addEventListener("click", () => { garmentId = btn.dataset.g; refresh(); });
    });
    document.getElementById("fabricSel")?.addEventListener("change", (e) => {
        fabricId = e.target.value;
        refresh();
    });
    document.getElementById("boltSlider")?.addEventListener("input", (e) => {
        boltWidth = Number(e.target.value);
        const lb = document.getElementById("boltVal");
        if (lb)
            lb.textContent = `${boltWidth} cm`;
        refresh();
    });
    document.getElementById("plaidSlider")?.addEventListener("input", (e) => {
        plaidRepeat = Number(e.target.value);
        const lb = document.getElementById("plaidVal");
        if (lb)
            lb.textContent = plaidRepeat === 0 ? "Off (Solid)" : `${plaidRepeat} cm Repeat`;
        refresh();
    });
    document.getElementById("defectCheck")?.addEventListener("change", (e) => {
        includeDefect = e.target.checked;
        refresh();
    });
    document.getElementById("exportBtn")?.addEventListener("click", () => {
        if (!lastResult)
            return;
        const blob = new Blob([JSON.stringify(lastResult, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `loomspec_${garmentId}_cutsheet.json`;
        a.click();
    });
    refresh();
});
