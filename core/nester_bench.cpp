#include "marker_nester.hpp"

#include <algorithm>
#include <cassert>
#include <chrono>
#include <iostream>
#include <vector>

using namespace loom;

int main() {
    std::vector<PatternPiece> coat = {
        {"Front Left Bodice", 42, 86, false},
        {"Front Right Bodice", 42, 86, false},
        {"Back Panel", 52, 88, false},
        {"Left Sleeve", 34, 62, false},
        {"Right Sleeve", 34, 62, false},
        {"Collar Stand", 44, 14, true},
        {"Welt Pocket L", 18, 22, true},
        {"Welt Pocket R", 18, 22, true},
        {"Front Facing L", 14, 82, false},
        {"Front Facing R", 14, 82, false},
    };

    // Assertion 1: Standard 150cm bolt nesting achieves >= 76% utilization with zero overlaps
    auto r1 = nest_marker(coat, 150.0, 1.5, 2.5, 320.0, 5.1, 24.0);
    assert(r1.placed.size() == coat.size());
    assert(r1.utilization_pct >= 76.0);
    for (std::size_t i = 0; i < r1.placed.size(); ++i) {
        for (std::size_t j = i + 1; j < r1.placed.size(); ++j) {
            assert(!overlaps(r1.placed[i].x_cm, r1.placed[i].y_cm, r1.placed[i].w_cm, r1.placed[i].h_cm,
                             r1.placed[j].x_cm, r1.placed[j].y_cm, r1.placed[j].w_cm, r1.placed[j].h_cm));
        }
    }

    // Assertion 2: Defect zone strictly avoided
    std::vector<DefectZone> defs = {{20.0, 10.0, 35.0, 28.0}};
    auto r2 = nest_marker(coat, 150.0, 1.5, 2.5, 320.0, 5.1, 24.0, defs);
    for (const auto& pl : r2.placed) {
        assert(!overlaps(pl.x_cm, pl.y_cm, pl.w_cm, pl.h_cm, defs[0].x_cm, defs[0].y_cm, defs[0].w_cm, defs[0].h_cm));
    }

    // Assertion 3: Grainline lock respected (non-rotatable pieces never rotated)
    for (const auto& pl : r1.placed) {
        if (pl.name.find("Bodice") != std::string::npos || pl.name.find("Sleeve") != std::string::npos) {
            assert(!pl.rotated);
        }
    }

    // Assertion 4: Tencel Lyocell (2.4 kgCO2e/kg) produces strictly lower carbon than Virgin Polyester (9.5)
    auto r_tencel = nest_marker(coat, 150.0, 1.5, 2.5, 220.0, 2.4, 18.0);
    auto r_poly = nest_marker(coat, 150.0, 1.5, 2.5, 220.0, 9.5, 11.0);
    assert(r_tencel.co2e_kg < r_poly.co2e_kg * 0.30);

    // P99 Latency Benchmark (1000 runs)
    std::vector<double> lat_us;
    lat_us.reserve(1000);
    for (int i = 0; i < 1000; ++i) {
        auto t0 = std::chrono::steady_clock::now();
        volatile double u = nest_marker(coat, 150.0, 1.5, 2.5, 320.0, 5.1, 24.0, defs).utilization_pct;
        (void)u;
        auto t1 = std::chrono::steady_clock::now();
        lat_us.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count());
    }
    std::sort(lat_us.begin(), lat_us.end());
    double p50 = lat_us[lat_us.size() / 2];
    double p99 = lat_us[static_cast<std::size_t>(lat_us.size() * 0.99)];

    std::cout << "LOOM_CPP17_PASS: 4/4 assertions | Util=" << r1.utilization_pct
              << "% | Len=" << r1.marker_length_cm << "cm | CO2e=" << r1.co2e_kg
              << "kg | P50=" << p50 << " us | P99=" << p99 << " us\n";
    return 0;
}
