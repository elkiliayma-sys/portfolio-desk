#pragma once

#include <vector>

namespace quant {

// Risk statistics of a return series. All "loss" figures are positive numbers.
struct RiskMetrics {
    double mean_return         = 0.0;  // mean return per period
    double volatility          = 0.0;  // sample standard deviation per period
    double skewness            = 0.0;  // third standardized moment
    double kurtosis            = 0.0;  // EXCESS kurtosis (0 for a normal distribution)
    double historical_var      = 0.0;  // historical Value-at-Risk
    double historical_es       = 0.0;  // historical Expected Shortfall
    double cornish_fisher_var  = 0.0;  // Cornish-Fisher adjusted VaR
    double cornish_fisher_cvar = 0.0;  // Cornish-Fisher adjusted CVaR (Expected Shortfall)
    double max_drawdown        = 0.0;  // maximum drawdown as a fraction (0.12 = 12%)
};

// Result of a block-bootstrap simulation of multi-period losses (positive numbers).
struct BootstrapRisk {
    double var = 0.0;             // Value-at-Risk of the horizon loss
    double es = 0.0;              // Expected Shortfall of the horizon loss
    double mean_return = 0.0;     // average simulated horizon return
    int    n_sims = 0;            // number of simulated paths
    int    horizon = 0;           // number of periods per path
};

class RiskEngine {
public:
    RiskEngine() = default;

    // `portfolio_returns`: periodic SIMPLE returns of the portfolio.
    // `confidence_level`:  e.g. 0.99 for a 99% VaR / CVaR.
    static RiskMetrics calculate_portfolio_risk(
        const std::vector<double>& portfolio_returns,
        double confidence_level = 0.99
    );

    // Block bootstrap Monte Carlo: resamples blocks of `block_length` consecutive returns to build
    // `n_sims` paths of `horizon` periods, then measures the loss distribution. Deterministic for a
    // given `seed`. Uses the C++ speed to run hundreds of thousands of paths in milliseconds.
    static BootstrapRisk bootstrap_risk(
        const std::vector<double>& returns,
        double confidence_level,
        int horizon,
        int n_sims,
        int block_length,
        unsigned long long seed
    );

    // Returns true only if BOTH the CVaR and the drawdown are within their limits.
    static bool validate_risk_limits(
        double current_cvar,
        double max_allowed_cvar,
        double max_drawdown,
        double max_allowed_drawdown
    );
};

} // namespace quant
