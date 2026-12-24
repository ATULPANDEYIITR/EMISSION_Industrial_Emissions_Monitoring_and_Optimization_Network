#include "emission/engine.hpp"

#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
double parse_number(const char* value, const char* name) {
    try {
        std::size_t consumed = 0;
        const std::string input(value);
        const double parsed = std::stod(input, &consumed);
        if (consumed != input.size()) {
            throw std::invalid_argument("trailing characters");
        }
        return parsed;
    } catch (const std::exception&) {
        throw std::invalid_argument(std::string("Invalid value for ") + name);
    }
}

void usage(const char* executable) {
    std::cerr << "Usage: " << executable
              << " --concentration MG_PER_NM3 --flow NM3_PER_HOUR --limit MG_PER_NM3\n";
}
}  // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--help") {
        usage(argv[0]);
        return 0;
    }
    if (argc != 7) {
        usage(argv[0]);
        return 2;
    }
    try {
        double concentration = 0.0;
        double flow = 0.0;
        double limit = 0.0;
        for (int index = 1; index < argc; index += 2) {
            const std::string option(argv[index]);
            if (option == "--concentration") {
                concentration = parse_number(argv[index + 1], "concentration");
            } else if (option == "--flow") {
                flow = parse_number(argv[index + 1], "flow");
            } else if (option == "--limit") {
                limit = parse_number(argv[index + 1], "limit");
            } else {
                throw std::invalid_argument("Unknown option: " + option);
            }
        }
        const auto result = emission::assess(concentration, flow, limit);
        std::cout << std::fixed << std::setprecision(4)
                  << "{\"mass_emission_kg_h\":" << result.mass_rate_kg_h
                  << ",\"within_limit\":" << (result.within_limit ? "true" : "false")
                  << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\n';
        return 2;
    }
}
