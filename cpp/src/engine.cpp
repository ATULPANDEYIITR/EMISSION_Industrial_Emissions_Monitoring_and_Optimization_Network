#include "emission/engine.hpp"

#include <cmath>
#include <stdexcept>

namespace emission {

namespace {
void validate(double value, const char* name, double minimum, double maximum) {
    if (!std::isfinite(value) || value < minimum || value > maximum) {
        throw std::invalid_argument(name);
    }
}
}  // namespace

double mass_emission_kg_h(double concentration_mg_nm3, double flow_nm3_h) {
    validate(concentration_mg_nm3, "concentration must be finite and within 0..100000", 0.0, 100000.0);
    validate(flow_nm3_h, "flow must be finite and greater than zero", 0.001, 1.0e9);
    return concentration_mg_nm3 * flow_nm3_h / 1.0e6;
}

EmissionResult assess(double concentration_mg_nm3, double flow_nm3_h, double limit_mg_nm3) {
    validate(limit_mg_nm3, "limit must be finite and greater than zero", 0.001, 100000.0);
    return {mass_emission_kg_h(concentration_mg_nm3, flow_nm3_h),
            concentration_mg_nm3 <= limit_mg_nm3};
}

}  // namespace emission
