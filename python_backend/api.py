"""HTTP / WebSocket API of the backend (FastAPI)."""
import asyncio
import contextlib
import hmac
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from python_backend.agents.risk_agent import HAS_CPP
from python_backend.config import settings
from python_backend.schemas import PipelineResult
from python_backend.services.hub import PipelineHub
from python_backend.services.market_data import sanitize_tickers
from python_backend.services.security import ConnectionCounter, SlidingWindowLimiter
from python_backend.services.storage import Storage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("portfolio.api")

app = FastAPI(
    title="Portfolio Desk API",
    version="3.0.0",
    description="Portfolio allocation, risk control and order execution.",
)

# Allow the Vite dev server (and the bundled frontend) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared services: one database, one hub of pipeline sessions, simple abuse protection.
storage = Storage(settings.db_path)
hub = PipelineHub(settings.max_sessions, storage, max_tickers=settings.max_tickers)
rest_limiter = SlidingWindowLimiter(settings.rest_per_minute, 60.0)
ws_counter = ConnectionCounter(settings.max_ws_per_ip)

MAX_MESSAGE_BYTES = 4096  # a configuration message is tiny; refuse anything bigger


def _token_ok(candidate: Optional[str]) -> bool:
    """True if authentication is disabled or the candidate token matches (constant-time comparison)."""
    if not settings.api_token:
        return True
    return candidate is not None and hmac.compare_digest(candidate, settings.api_token)


def require_token(x_api_key: Optional[str] = Header(default=None)) -> None:
    """REST dependency: check the X-API-Key header when PD_API_TOKEN is set."""
    if not _token_ok(x_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


def rate_limit(request: Request) -> None:
    """REST dependency: limit analysis requests per client IP."""
    ip = request.client.host if request.client else "unknown"
    if not rest_limiter.allow(ip):
        raise HTTPException(status_code=429, detail="Too many requests, please slow down.")


class PortfolioRequest(BaseModel):
    """Body of POST /api/v1/optimize-portfolio."""
    tickers: List[str]
    capital: Optional[float] = None  # amount to invest (USD)


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    """Simple health check."""
    return {
        "status": "online",
        "service": "Portfolio Desk",
        "risk_engine": "C++20 Native" if HAS_CPP else "Python Fallback",
        "default_tickers": settings.default_tickers,
        "sessions": len(hub),
        "auth_required": bool(settings.api_token),
    }


@app.post("/api/v1/optimize-portfolio", response_model=PipelineResult,
          dependencies=[Depends(require_token), Depends(rate_limit)])
def optimize_portfolio(payload: PortfolioRequest) -> Any:
    """Run (or reuse) the pipeline for this configuration and return the latest result."""
    tickers = sanitize_tickers(payload.tickers, settings.max_tickers)
    if not tickers:
        raise HTTPException(status_code=400, detail="The ticker list is empty or invalid.")
    try:
        session = hub.get_session(tickers, payload.capital)
        _, result = hub.refresh(session)   # sync endpoint: FastAPI runs it in a thread pool
        return result
    except Exception as exc:  # noqa: BLE001
        logger.exception("Pipeline error")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/v1/decisions", dependencies=[Depends(require_token)])
def get_decisions(limit: int = Query(20, ge=1, le=200)) -> List[Dict[str, Any]]:
    """Audit trail: the most recent risk-control decisions."""
    return storage.recent_decisions(limit)


@app.get("/api/v1/fills", dependencies=[Depends(require_token)])
def get_fills(limit: int = Query(50, ge=1, le=500)) -> List[Dict[str, Any]]:
    """The most recent executed orders."""
    return storage.recent_fills(limit)


@app.websocket("/ws/portfolio")
async def websocket_portfolio(websocket: WebSocket, token: Optional[str] = Query(default=None)) -> None:
    """Live feed. A full result is sent only when the data changed; otherwise a light heartbeat.

    Messages accepted from the client:
      {"action": "set_tickers", "tickers": ["AAPL", ...], "capital": 100000, "request_id": "abc"}
      {"action": "refresh"}
    """
    ip = websocket.client.host if websocket.client else "unknown"
    if not _token_ok(token):
        await websocket.close(code=4401)          # unauthorized
        return
    if not ws_counter.acquire(ip):
        await websocket.close(code=4429)          # too many connections from this address
        return

    await websocket.accept()
    state: Dict[str, Any] = {
        "session": hub.get_session(settings.default_tickers, settings.capital),
        "sent_version": None,        # last result version sent to THIS client
        "request_id": None,          # echoed so the client knows which configuration it is looking at
        "last_config": 0.0,
    }
    wake = asyncio.Event()  # set to trigger an immediate refresh

    async def receiver() -> None:
        """Listen for client messages while the main loop keeps streaming results."""
        while True:
            raw = await websocket.receive_text()  # raises WebSocketDisconnect when the client leaves
            if len(raw) > MAX_MESSAGE_BYTES:
                await websocket.send_text(json.dumps({"error": "Message too large."}))
                continue
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            action = msg.get("action") if isinstance(msg, dict) else None
            if action == "set_tickers":
                now = time.monotonic()
                if now - state["last_config"] < settings.config_min_interval:
                    await websocket.send_text(json.dumps({"error": "Too many changes, please wait a moment."}))
                    continue
                tickers = sanitize_tickers(msg.get("tickers", []), settings.max_tickers)
                if not tickers:
                    await websocket.send_text(json.dumps({"error": "No valid ticker."}))
                    continue
                state["last_config"] = now
                state["session"] = hub.get_session(tickers, msg.get("capital"))
                state["sent_version"] = None                  # force a full result for the new configuration
                state["request_id"] = str(msg.get("request_id"))[:64] if msg.get("request_id") else None
                wake.set()
            elif action == "refresh":
                wake.set()

    recv_task = asyncio.create_task(receiver())
    try:
        while not recv_task.done():
            session = state["session"]
            try:
                # The pipeline is CPU / network bound: run it in a thread to keep the server responsive.
                version, result = await asyncio.to_thread(hub.refresh, session)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Pipeline error (WebSocket)")
                await websocket.send_text(json.dumps({"error": f"Pipeline error: {exc}"}))
                version, result = None, None

            if session is not state["session"]:
                continue  # the configuration changed while computing: discard this result and recompute

            if result is not None and version != state["sent_version"]:
                payload = {**result, "request_id": state["request_id"]}          # full result (data changed)
                state["sent_version"] = version
            else:
                payload = {                                                      # nothing new: tiny heartbeat
                    "type": "heartbeat", "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "cycle": result["cycle"] if result else 0, "data_version": version,
                    "next_refresh_s": settings.tick_seconds, "request_id": state["request_id"],
                }
            await websocket.send_text(json.dumps(payload, allow_nan=False))

            # Wait for the next tick, or earlier if the client changed the settings.
            wake.clear()
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(wake.wait(), timeout=settings.tick_seconds)
    except (WebSocketDisconnect, RuntimeError):
        logger.info("WebSocket client disconnected")
    finally:
        ws_counter.release(ip)
        recv_task.cancel()
        with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
            await recv_task


# Compiled frontend (Docker image) served by FastAPI; in development use `npm run dev`.
_DIST = Path(__file__).resolve().parent.parent / "frontend_ui" / "dist"
if _DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="frontend")
else:
    @app.get("/")
    def root() -> Dict[str, str]:
        return {"status": "Portfolio Desk API online", "hint": "Start the frontend: cd frontend_ui && npm run dev"}
