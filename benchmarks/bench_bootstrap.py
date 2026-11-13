"""Benchmark of the multi-day bootstrap simulation: C++ engine vs numpy.

Run from the project root:  python benchmarks/bench_bootstrap.py
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from python_backend.agents.risk_agent import HAS_CPP, bootstrap_risk_py  # noqa: E402

if HAS_CPP:
    import cpp_risk

returns = np.random.default_rng(1).normal(0.0004, 0.012, 500)
print(f"{'paths':>10} | {'numpy (ms)':>11} | {'C++ (ms)':>9} | speed-up")
for n in (100_000, 1_000_000):
    t = time.perf_counter()
    bootstrap_risk_py(returns, 0.99, 10, n, 5, 42)
    numpy_ms = (time.perf_counter() - t) * 1000
    if HAS_CPP:
        t = time.perf_counter()
        cpp_risk.RiskEngine.bootstrap_risk(returns.tolist(), 0.99, 10, n, 5, 42)
        cpp_ms = (time.perf_counter() - t) * 1000
        print(f"{n:>10,} | {numpy_ms:>11.1f} | {cpp_ms:>9.1f} | x{numpy_ms / cpp_ms:.1f}")
    else:
        print(f"{n:>10,} | {numpy_ms:>11.1f} | {'not built':>9} |")
