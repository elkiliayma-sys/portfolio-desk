#include "risk_engine.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <cstdint>
#include <stdexcept>

namespace quant {

namespace {

constexpr double kPi = 3.14159265358979323846;

// Standard normal probability density function.
double normal_pdf(double x) {
    return std::exp(-0.5 * x * x) / std::sqrt(2.0 * kPi);
}

// Inverse of the standard normal CDF (Acklam's algorithm, relative error < 1.2e-9).
double normal_quantile(double p) {
    if (p <= 0.0 || p >= 1.0) {
        throw std::invalid_argument("normal_quantile: p must be in (0, 1)");
    }
    static const double a[] = {-3.969683028665376e+01, 2.209460984245205e+02,
                               -2.759285104469687e+02, 1.383577518672690e+02,
                               -3.066479806614716e+01, 2.506628277459239e+00};
    static const double b[] = {-5.447609879822406e+01, 1.615858368580409e+02,
                               -1.556989798598866e+02, 6.680131188771972e+01,
                               -1.328068155288572e+01};
    static const double c[] = {-7.784894002430293e-03, -3.223964580411365e-01,
                               -2.400758277161838e+00, -2.549732539343734e+00,
                               4.374664141464968e+00, 2.938163982698783e+00};
    static const double d[] = {7.784695709041462e-03, 3.224671290700398e-01,
                               2.445134137142996e+00, 3.754408661907416e+00};
    const double p_low = 0.02425;
    const double p_high = 1.0 - p_low;

    if (p < p_low) {  // lower tail
        double q = std::sqrt(-2.0 * std::log(p));
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0);
    }
    if (p > p_high) {  // upper tail
        double q = std::sqrt(-2.0 * std::log(1.0 - p));
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
                ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0);
    }
    double q = p - 0.5;  // central region
    double r = q * q;
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q /
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0);
}

// Small, fast pseudo-random generator (xoshiro256++, seeded with splitmix64). Much faster than
// std::mt19937_64 + uniform_int_distribution, which matters for millions of draws.
class FastRng {
public:
    explicit FastRng(std::uint64_t seed) {
        for (auto& v : state_) {                       // splitmix64 expands one seed into 4 words
            seed += 0x9E3779B97F4A7C15ULL;
            std::uint64_t z = seed;
            z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
            z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
            v = z ^ (z >> 31);
        }
    }
    std::uint64_t next() {
        const std::uint64_t result = rotl(state_[0] + state_[3], 23) + state_[0];
        const std::uint64_t t = state_[1] << 17;
        state_[2] ^= state_[0]; state_[3] ^= state_[1];
        state_[1] ^= state_[2]; state_[0] ^= state_[3];
        state_[2] ^= t;
        state_[3] = rotl(state_[3], 45);
        return result;
    }
    // Uniform integer in [0, range) using the top 53 bits (bias is negligible for small ranges).
    std::size_t below(std::size_t range) {
        const double u = static_cast<double>(next() >> 11) * (1.0 / 9007199254740992.0);
        return static_cast<std::size_t>(u * static_cast<double>(range));
    }
private:
    static std::uint64_t rotl(std::uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
    std::uint64_t state_[4];
};

} // namespace

RiskMetrics RiskEngine::calculate_portfolio_risk(
    const std::vector<double>& returns, double confidence_level) {

    if (confidence_level <= 0.5 || confidence_level >= 1.0) {
        throw std::invalid_argument("confidence_level must be in (0.5, 1)");
    }

    RiskMetrics m;
    const std::size_t n = returns.size();
    if (n < 4) {
        return m;  // not enough points for third and fourth moments
    }
    const double dn = static_cast<double>(n);
    const double alpha = 1.0 - confidence_level;

    // --- Moments -----------------------------------------------------------
    m.mean_return = std::accumulate(returns.begin(), returns.end(), 0.0) / dn;

    double m2 = 0.0, m3 = 0.0, m4 = 0.0;
    for (double r : returns) {
        const double d = r - m.mean_return;
        const double d2 = d * d;
        m2 += d2;
        m3 += d2 * d;
        m4 += d2 * d2;
    }
    const double var_pop = m2 / dn;
    m.volatility = std::sqrt(m2 / (dn - 1.0));
    if (var_pop > 1e-18) {
        m.skewness = (m3 / dn) / std::pow(var_pop, 1.5);
        m.kurtosis = (m4 / dn) / (var_pop * var_pop) - 3.0;
    }

    // --- Historical VaR / ES -----------------------------------------------
    std::vector<double> sorted(returns);
    std::sort(sorted.begin(), sorted.end());
    std::size_t tail = static_cast<std::size_t>(std::ceil(alpha * dn));
    tail = std::max<std::size_t>(1, std::min(tail, n));
    m.historical_var = std::max(0.0, -sorted[tail - 1]);
    double tail_sum = 0.0;
    for (std::size_t i = 0; i < tail; ++i) tail_sum += sorted[i];
    m.historical_es = std::max(0.0, -(tail_sum / static_cast<double>(tail)));

    // --- Cornish-Fisher ----------------------------------------------------
    const double z = normal_quantile(alpha);  // negative (e.g. -2.326 at 99%)
    const double S = m.skewness;
    const double K = m.kurtosis;
    const double z2 = z * z;
    const double z3 = z2 * z;

    // Adjusted quantile (Cornish-Fisher expansion).
    const double z_cf = z + (z2 - 1.0) * S / 6.0
                          + (z3 - 3.0 * z) * K / 24.0
                          - (2.0 * z3 - 5.0 * z) * S * S / 36.0;
    m.cornish_fisher_var = std::max(0.0, -(m.mean_return + m.volatility * z_cf));

    // Modified Expected Shortfall (Boudt, Peterson & Croux, 2008) using Hermite polynomials.
    const double H3 = z3 - 3.0 * z;
    const double H4 = z2 * z2 - 6.0 * z2 + 3.0;
    const double H6 = z3 * z3 - 15.0 * z2 * z2 + 45.0 * z2 - 15.0;
    const double bracket = 1.0 + (S / 6.0) * H3 + (K / 24.0) * H4 + (S * S / 72.0) * H6;
    double cf_es = -m.mean_return + m.volatility * (normal_pdf(z) / alpha) * bracket;

    // Safeguard: the expansion becomes unstable for extreme skewness / kurtosis.
    // An Expected Shortfall can never be below the VaR nor below the historical ES.
    cf_es = std::max({cf_es, m.cornish_fisher_var, m.historical_es});
    m.cornish_fisher_cvar = std::max(0.0, cf_es);

    // --- Maximum drawdown (equity curve built from simple returns) ---------
    double equity = 1.0, peak = 1.0, max_dd = 0.0;
    for (double r : returns) {
        equity *= (1.0 + r);
        peak = std::max(peak, equity);
        if (peak > 0.0) max_dd = std::max(max_dd, (peak - equity) / peak);
    }
    m.max_drawdown = max_dd;

    return m;
}

BootstrapRisk RiskEngine::bootstrap_risk(
    const std::vector<double>& returns, double confidence_level,
    int horizon, int n_sims, int block_length, unsigned long long seed) {

    if (confidence_level <= 0.5 || confidence_level >= 1.0) {
        throw std::invalid_argument("confidence_level must be in (0.5, 1)");
    }
    if (horizon < 1 || n_sims < 1 || block_length < 1) {
        throw std::invalid_argument("horizon, n_sims and block_length must be >= 1");
    }
    const std::size_t n = returns.size();
    const std::size_t block = static_cast<std::size_t>(block_length);
    if (n < block) {
        throw std::invalid_argument("not enough returns for the requested block length");
    }

    FastRng rng(seed);
    const std::size_t n_starts = n - block + 1;       // possible block start positions

    std::vector<double> losses(static_cast<std::size_t>(n_sims));
    double sum_ret = 0.0;
    for (int s = 0; s < n_sims; ++s) {
        double equity = 1.0;
        int done = 0;
        while (done < horizon) {                       // draw consecutive blocks until the horizon is filled
            const std::size_t start = rng.below(n_starts);
            for (std::size_t k = 0; k < block && done < horizon; ++k, ++done) {
                equity *= (1.0 + returns[start + k]);
            }
        }
        losses[static_cast<std::size_t>(s)] = -(equity - 1.0);   // loss = -(horizon return)
        sum_ret += equity - 1.0;
    }

    // Tail statistics: sort only what is needed (nth_element is O(n)).
    const double alpha = 1.0 - confidence_level;
    std::size_t tail = static_cast<std::size_t>(std::ceil(alpha * n_sims));
    tail = std::max<std::size_t>(1, std::min(tail, losses.size()));
    const std::size_t k = losses.size() - tail;
    std::nth_element(losses.begin(), losses.begin() + static_cast<std::ptrdiff_t>(k), losses.end());

    BootstrapRisk out;
    out.var = std::max(0.0, losses[k]);
    double tail_sum = 0.0;
    for (std::size_t i = k; i < losses.size(); ++i) tail_sum += losses[i];
    out.es = std::max(0.0, tail_sum / static_cast<double>(tail));
    out.mean_return = sum_ret / static_cast<double>(n_sims);
    out.n_sims = n_sims;
    out.horizon = horizon;
    return out;
}

bool RiskEngine::validate_risk_limits(
    double current_cvar, double max_allowed_cvar,
    double max_drawdown, double max_allowed_drawdown) {
    return current_cvar <= max_allowed_cvar && max_drawdown <= max_allowed_drawdown;
}

} // namespace quant
