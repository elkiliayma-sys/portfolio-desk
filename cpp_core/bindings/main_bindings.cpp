// Python bindings (pybind11) exposing the C++ risk engine as the `cpp_risk` module.
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "risk_engine.hpp"

namespace py = pybind11;

PYBIND11_MODULE(cpp_risk, m) {
    m.doc() = "High-performance C++20 portfolio risk engine";

    py::class_<quant::RiskMetrics>(m, "RiskMetrics")
        .def(py::init<>())
        .def_readwrite("mean_return", &quant::RiskMetrics::mean_return)
        .def_readwrite("volatility", &quant::RiskMetrics::volatility)
        .def_readwrite("skewness", &quant::RiskMetrics::skewness)
        .def_readwrite("kurtosis", &quant::RiskMetrics::kurtosis)
        .def_readwrite("historical_var", &quant::RiskMetrics::historical_var)
        .def_readwrite("historical_es", &quant::RiskMetrics::historical_es)
        .def_readwrite("cornish_fisher_var", &quant::RiskMetrics::cornish_fisher_var)
        .def_readwrite("cornish_fisher_cvar", &quant::RiskMetrics::cornish_fisher_cvar)
        .def_readwrite("max_drawdown", &quant::RiskMetrics::max_drawdown);

    py::class_<quant::BootstrapRisk>(m, "BootstrapRisk")
        .def(py::init<>())
        .def_readwrite("var", &quant::BootstrapRisk::var)
        .def_readwrite("es", &quant::BootstrapRisk::es)
        .def_readwrite("mean_return", &quant::BootstrapRisk::mean_return)
        .def_readwrite("n_sims", &quant::BootstrapRisk::n_sims)
        .def_readwrite("horizon", &quant::BootstrapRisk::horizon);

    py::class_<quant::RiskEngine>(m, "RiskEngine")
        .def(py::init<>())
        .def_static("calculate_portfolio_risk", &quant::RiskEngine::calculate_portfolio_risk,
                    py::arg("portfolio_returns"), py::arg("confidence_level") = 0.99)
        // The simulation is long-running: release the GIL so other Python threads keep running.
        .def_static("bootstrap_risk", &quant::RiskEngine::bootstrap_risk,
                    py::arg("returns"), py::arg("confidence_level") = 0.99, py::arg("horizon") = 10,
                    py::arg("n_sims") = 200000, py::arg("block_length") = 5, py::arg("seed") = 42,
                    py::call_guard<py::gil_scoped_release>())
        .def_static("validate_risk_limits", &quant::RiskEngine::validate_risk_limits,
                    py::arg("current_cvar"), py::arg("max_allowed_cvar"),
                    py::arg("max_drawdown"), py::arg("max_allowed_drawdown"));
}
