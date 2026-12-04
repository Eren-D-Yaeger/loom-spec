#pragma once

#include <algorithm>
#include <cmath>
#include <string>
#include <vector>

namespace loom {

struct PatternPiece {
    std::string name;
    double width_cm = 40.0;
    double height_cm = 60.0;
    bool allow_rotate_90 = false; // False = warp grainline locked (0/180 deg only)
};

struct DefectZone {
    double x_cm = 0.0;
    double y_cm = 0.0;
    double w_cm = 0.0;
    double h_cm = 0.0;
};

struct PlacedPiece {
    std::string name;
    double x_cm = 0.0;
    double y_cm = 0.0;
    double w_cm = 0.0;
    double h_cm = 0.0;
    bool rotated = false;
};

struct NestingResult {
    std::vector<PlacedPiece> placed;
    double bolt_width_cm = 150.0;
    double marker_length_cm = 0.0;
    double piece_area_m2 = 0.0;
    double total_bolt_area_m2 = 0.0;
    double utilization_pct = 0.0;
    double scrap_area_m2 = 0.0;
    double fabric_mass_kg = 0.0;
    double co2e_kg = 0.0;
    double fabric_cost_usd = 0.0;
};

inline bool overlaps(double x1, double y1, double w1, double h1,
                     double x2, double y2, double w2, double h2) {
    return !(x1 + w1 <= x2 + 1e-6 || x2 + w2 <= x1 + 1e-6 ||
             y1 + h1 <= y2 + 1e-6 || y2 + h2 <= y1 + 1e-6);
}

// Deterministic Bottom-Left-Fill Strip Packer with grainline lock, seam allowance, shrinkage & defect avoidance
inline NestingResult nest_marker(
    const std::vector<PatternPiece>& pieces,
    double bolt_width_cm,
    double seam_allowance_cm,
    double shrinkage_pct,
    double gsm,
    double co2_per_kg,
    double price_per_m_usd,
    const std::vector<DefectZone>& defects = {}
) {
    NestingResult res;
    res.bolt_width_cm = bolt_width_cm;
    const double shrink_mult = 1.0 + shrinkage_pct / 100.0;

    struct Prep {
        std::string name;
        double w;
        double h;
        bool rot_ok;
    };
    std::vector<Prep> sorted;
    sorted.reserve(pieces.size());
    for (const auto& p : pieces) {
        double w = (p.width_cm + 2.0 * seam_allowance_cm) * shrink_mult;
        double h = (p.height_cm + 2.0 * seam_allowance_cm) * shrink_mult;
        sorted.push_back(Prep{p.name, w, h, p.allow_rotate_90});
    }
    // Sort by tallest / largest area descending (classic FFDH / BLF heuristic)
    std::sort(sorted.begin(), sorted.end(), [](const Prep& a, const Prep& b) {
        return (a.w * a.h) > (b.w * b.h);
    });

    double max_y = 0.0;
    double used_area_cm2 = 0.0;

    for (const auto& p : sorted) {
        // Candidate y coordinates: 0 and top edges of all placed pieces & defects
        std::vector<double> cand_y = {0.0};
        for (const auto& pl : res.placed) cand_y.push_back(pl.y_cm + pl.h_cm);
        for (const auto& df : defects) cand_y.push_back(df.y_cm + df.h_cm);
        std::sort(cand_y.begin(), cand_y.end());
        cand_y.erase(std::unique(cand_y.begin(), cand_y.end()), cand_y.end());

        std::vector<double> cand_x = {0.0};
        for (const auto& pl : res.placed) cand_x.push_back(pl.x_cm + pl.w_cm);
        for (const auto& df : defects) cand_x.push_back(df.x_cm + df.w_cm);
        std::sort(cand_x.begin(), cand_x.end());
        cand_x.erase(std::unique(cand_x.begin(), cand_x.end()), cand_x.end());

        bool found = false;
        PlacedPiece best;
        double best_score = 1e18;

        int orientations = p.rot_ok ? 2 : 1;
        for (int o = 0; o < orientations; ++o) {
            double pw = (o == 0) ? p.w : p.h;
            double ph = (o == 0) ? p.h : p.w;
            if (pw > bolt_width_cm + 1e-6) continue;

            for (double y : cand_y) {
                for (double x : cand_x) {
                    if (x + pw > bolt_width_cm + 1e-6) continue;
                    bool clash = false;
                    for (const auto& pl : res.placed) {
                        if (overlaps(x, y, pw, ph, pl.x_cm, pl.y_cm, pl.w_cm, pl.h_cm)) { clash = true; break; }
                    }
                    if (clash) continue;
                    for (const auto& df : defects) {
                        if (overlaps(x, y, pw, ph, df.x_cm, df.y_cm, df.w_cm, df.h_cm)) { clash = true; break; }
                    }
                    if (clash) continue;
                    double score = (y + ph) * 1000.0 + x;
                    if (score < best_score) {
                        best_score = score;
                        best = PlacedPiece{p.name, x, y, pw, ph, o == 1};
                        found = true;
                    }
                }
            }
        }
        if (!found) {
            best = PlacedPiece{p.name, 0.0, max_y, p.w, p.h, false};
        }
        res.placed.push_back(best);
        max_y = std::max(max_y, best.y_cm + best.h_cm);
        used_area_cm2 += best.w_cm * best.h_cm;
    }

    res.marker_length_cm = max_y;
    res.piece_area_m2 = used_area_cm2 / 10000.0;
    res.total_bolt_area_m2 = (bolt_width_cm * max_y) / 10000.0;
    res.utilization_pct = (res.total_bolt_area_m2 > 0.0) ? (res.piece_area_m2 / res.total_bolt_area_m2 * 100.0) : 0.0;
    res.scrap_area_m2 = std::max(0.0, res.total_bolt_area_m2 - res.piece_area_m2);
    res.fabric_mass_kg = res.total_bolt_area_m2 * (gsm / 1000.0);
    res.co2e_kg = res.fabric_mass_kg * co2_per_kg;
    res.fabric_cost_usd = (max_y / 100.0) * price_per_m_usd;
    return res;
}

} // namespace loom
