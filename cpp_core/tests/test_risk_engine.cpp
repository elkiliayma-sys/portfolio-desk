// Standalone unit tests for the C++ risk engine (no framework needed).
// Build & run:  g++ -std=c++20 -Iinclude src/risk_engine.cpp tests/test_risk_engine.cpp -o t && ./t
#include "risk_engine.hpp"

#include <cmath>
#include <iostream>
#include <random>
#include <vector>

static int failures = 0;

#define CHECK(cond, msg)                                              \
    do {                                                              \
        if (!(cond)) { std::cerr << "FAIL: " << msg << "\n"; ++failures; } \
    } while (0)

static std::vector<double> normal_returns(std::size_t n, double mu, double sigma, unsigned seed) {
    std::mt19937 gen(seed);
    std::normal_distribution<double> nd(mu, sigma);
    std::vector<double> r(n);
    for (auto& x : r) x = nd(gen);
    return r;
}

int main() {
    using quant::RiskEngine;

    // 1. Normal data: Cornish-Fisher must be close to the closed-form normal VaR / ES.
    auto r = normal_returns(200000, 0.0005, 0.01, 1);
    auto m = RiskEngine::calculate_portfolio_risk(r, 0.99);
    CHECK(std::abs(m.volatility - 0.01) < 2e-4, "volatility close to 1%");
    CHECK(std::abs(m.skewness) < 0.05 && std::abs(m.kurtosis) < 0.1, "normal data has ~0 skew / excess kurtosis");
    CHECK(std::abs(m.cornish_fisher_var - (2.326348 * 0.01 - 0.0005)) < 5e-4, "CF VaR ~ normal VaR");
    CHECK(m.cornish_fisher_cvar >= m.cornish_fisher_var, "CVaR >= VaR");
    CHECK(m.cornish_fisher_cvar >= m.historical_es - 1e-12, "CVaR >= historical ES (safeguard)");

    // 2. Too few observations -> zeros, no crash.
    auto tiny = RiskEngine::calculate_portfolio_risk({0.01, 0.02}, 0.99);
    CHECK(tiny.volatility == 0.0, "n < 4 returns an empty result");

    // 3. Drawdown of a known path: +10%, -20%, +5% -> peak 1.1, trough 0.88 -> 20%.
    auto dd = RiskEngine::calculate_portfolio_risk({0.10, -0.20, 0.05, 0.0}, 0.9);
    CHECK(std::abs(dd.max_drawdown - 0.20) < 1e-12, "max drawdown of a known path");

    // 4. Limits.
    CHECK(RiskEngine::validate_risk_limits(0.04, 0.05, 0.10, 0.15), "within limits");
    CHECK(!RiskEngine::validate_risk_limits(0.06, 0.05, 0.10, 0.15), "CVaR breach");
    CHECK(!RiskEngine::validate_risk_limits(0.04, 0.05, 0.20, 0.15), "drawdown breach");

    // 5. Bootstrap: deterministic, and close to sqrt(h) scaling for i.i.d. data.
    auto d = normal_returns(2000, 0.0, 0.01, 7);
    auto b1 = RiskEngine::bootstrap_risk(d, 0.99, 10, 100000, 1, 123);
    auto b2 = RiskEngine::bootstrap_risk(d, 0.99, 10, 100000, 1, 123);
    CHECK(b1.var == b2.var && b1.es == b2.es, "bootstrap is deterministic for a fixed seed");
    CHECK(b1.es >= b1.var, "bootstrap ES >= VaR");
    const double expected = 2.326 * 0.01 * std::sqrt(10.0);
    CHECK(std::abs(b1.var - expected) / expected < 0.08, "10-day bootstrap VaR ~ sqrt(10) scaling");

    // 6. Invalid arguments throw.
    bool threw = false;
    try { RiskEngine::bootstrap_risk(d, 0.99, 0, 10, 1, 1); } catch (const std::invalid_argument&) { threw = true; }
    CHECK(threw, "invalid horizon throws");
    threw = false;
    try { RiskEngine::calculate_portfolio_risk(d, 1.5); } catch (const std::invalid_argument&) { threw = true; }
    CHECK(threw, "invalid confidence throws");

    if (failures == 0) std::cout << "All C++ tests passed\n";
    return failures == 0 ? 0 : 1;
}
