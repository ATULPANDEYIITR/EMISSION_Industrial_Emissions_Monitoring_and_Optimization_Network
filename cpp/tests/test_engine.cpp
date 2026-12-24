#include "emission/engine.hpp"

#include <cmath>
#include <stdexcept>

int main() {
    if (std::abs(emission::mass_emission_kg_h(50.0, 100000.0) - 5.0) > 1e-9) return 1;
    if (!emission::assess(40.0, 100000.0, 50.0).within_limit) return 2;
    if (emission::assess(60.0, 100000.0, 50.0).within_limit) return 3;
    bool rejected_negative = false;
    try { (void)emission::mass_emission_kg_h(-1.0, 100000.0); }
    catch (const std::invalid_argument&) { rejected_negative = true; }
    if (!rejected_negative) return 4;
    bool rejected_nan = false;
    try { (void)emission::mass_emission_kg_h(NAN, 100000.0); }
    catch (const std::invalid_argument&) { rejected_nan = true; }
    if (!rejected_nan) return 5;
    return 0;
}
