# Portfolio Desk

Portfolio allocation, risk control and order execution.
Pick assets and an amount to invest: the app builds the allocation, measures and limits the risk, validates its own
models out-of-sample and simulates the orders with realistic costs.

```
Market data -> Macro analysis -> Signal generation -> Risk control (C++) -> Order execution
                                      \__ validation: walk-forward backtest, forecast IC test, VaR back-test __/
```

## What each step does

| Step | Code | Role |
|---|---|---|
| Macro analysis | `agents/macro_agent.py`, `services/indicators.py` | News lexicon (phrases, negation) + VIX, equity trend, yield curve -> regime -> maximum exposure (100 / 85 / 60%) |
| Signal generation | `agents/alpha_agent.py`, `models/forecasters.py`, `models/optimizer.py` | Momentum + mean reversion; a forecast model **only if it beats them out-of-sample**; risk-parity weights tilted by the signals (uses the covariance) |
| Risk control | `agents/risk_agent.py`, `cpp_core/` | Cornish-Fisher and filtered-simulation CVaR (the more conservative binds), drawdown, 10-day bootstrap stress test, automatic de-risking |
| Order execution | `agents/execution_agent.py`, `models/execution_policy.py` | Whole-share orders, half-spread + volume-based impact + commission, cash constraints, positions saved in SQLite |
| Validation | `services/backtest.py`, `services/validation.py` | Walk-forward backtest vs equal weight, information-coefficient test, Kupiec VaR back-test |
| Serving | `services/hub.py`, `api.py`, `schemas.py` | One shared pipeline per configuration, recomputed only when data changes, typed REST responses, optional API key, rate limits |

## Run locally

On Windows, double-click `start_windows.bat` (installs everything and starts both servers). Manual steps:

```bash
# Backend
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cd cpp_core && python setup.py build_ext --inplace && cd ..   # optional: builds the C++ risk engine
uvicorn python_backend.api:app --port 8000

# Frontend (second terminal)
cd frontend_ui
npm install
npm run dev                       # http://localhost:5173
```

If the C++ module is not built, a Python replica of the same formulas is used. Without network access the app
switches to simulated data, says so in the interface, and **does not execute orders**.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest                  # Python tests (C++ parity and API tests run when the module / FastAPI are available)

cd cpp_core                       # C++ unit tests
g++ -std=c++20 -O2 -Iinclude src/risk_engine.cpp tests/test_risk_engine.cpp -o test_risk_engine && ./test_risk_engine
```

GitHub Actions (`.github/workflows/ci.yml`) runs the C++ tests, the Python tests with the native module built, and the
frontend type-check + build on every push. `tests/test_schema_sync.py` fails if a field of `schemas.py` is missing from
`frontend_ui/src/types/index.ts`.

## Docker

```bash
docker compose up --build         # http://localhost:8000 (frontend + API); positions and history live in a volume
```

## API

- `GET  /api/health`
- `POST /api/v1/optimize-portfolio` with `{"tickers": ["AAPL","MSFT"], "capital": 100000}` (typed response, see `/docs`)
- `GET  /api/v1/decisions` and `GET /api/v1/fills`: audit trail stored in SQLite
- `WS   /ws/portfolio`: a full result when the data changed, otherwise a ~100-byte heartbeat every 5 s.
  Client messages: `{"action":"set_tickers","tickers":[...],"capital":100000,"request_id":"..."}` and `{"action":"refresh"}`

Protection: set `PD_API_TOKEN` to require an API key (`X-API-Key` header, or `?token=` on the WebSocket; for the
frontend put `VITE_API_TOKEN` in `frontend_ui/.env.local`). A key shipped in a web page is only a light barrier. Requests
are rate-limited per IP, WebSocket connections are capped per IP, and configuration changes are throttled.

## Configuration (environment variables, prefix `PD_`)

| Variable | Default | Meaning |
|---|---|---|
| `TICKERS`, `CAPITAL` | AAPL,MSFT,NVDA,JPM,GS / 100000 | Defaults of a new session |
| `HISTORY_PERIOD` | 2y | History used (needs >= ~1.5 years for backtests) |
| `MAX_CVAR`, `MAX_DRAWDOWN`, `CONFIDENCE` | 0.05 / 0.15 / 0.99 | Risk limits |
| `OPTIMIZER` | risk_parity_tilt | or `min_variance`, `signal` |
| `FORECASTER`, `FORECAST_MIN_IC` | lstm / 0.01 | `lstm` (falls back to ridge without PyTorch), `ridge`, `none` |
| `BT_LOOKBACK`, `BT_REBALANCE` | 126 / 21 | Walk-forward windows (days) |
| `COMMISSION_BPS`, `HALF_SPREAD_BPS` | 1 / 2 | Execution costs |
| `BOOTSTRAP_SIMS`, `BOOTSTRAP_HORIZON` | 200000 / 10 | Stress simulation |
| `DB_PATH` | data/portfolio.db | SQLite file |
| `API_TOKEN`, `MAX_WS_PER_IP`, `REST_PER_MINUTE`, `MAX_SESSIONS` | empty / 10 / 30 / 32 | Protection and capacity |

## C++ engine benchmark

The bootstrap stress test (10-day paths, 5-day blocks) is where native code pays off. Measured on a single-core sandbox
(`python benchmarks/bench_bootstrap.py` reproduces it on your machine):

| Paths | numpy | C++ | Speed-up |
|---|---|---|---|
| 100,000 | 23 ms | 1.9 ms | ~12x |
| 1,000,000 | 93 ms | 32 ms | ~3x |

## Honest limits

- Prices are daily: orders are simulated with modeled (not observed) spread and impact.
- The walk-forward backtest uses the momentum / mean-reversion signals, the optimizer and the risk limits; the forecast
  model is validated separately (IC test) rather than re-trained at every rebalance.
- The Kupiec test has low power at 99% with ~250 forecasts: a "pass" is weak evidence.
