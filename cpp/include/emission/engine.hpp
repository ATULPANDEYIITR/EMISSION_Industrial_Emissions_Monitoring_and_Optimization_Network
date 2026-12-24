#pragma once

namespace emission {

struct EmissionResult {
    double mass_rate_kg_h;
    bool within_limit;
};

double mass_emission_kg_h(double concentration_mg_nm3, double flow_nm3_h);
EmissionResult assess(double concentration_mg_nm3, double flow_nm3_h, double limit_mg_nm3);

}  // namespace emission
