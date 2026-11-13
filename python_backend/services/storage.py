"""SQLite persistence: positions, order fills and the audit trail of risk decisions.

Uses only the standard library. A single connection is shared and protected by a lock, so the
object can be used from the thread pool that runs the pipeline.
"""
import hashlib
import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


def session_id(tickers: List[str], capital: float) -> str:
    """Stable identifier of a (assets, amount) configuration."""
    raw = ",".join(sorted(tickers)) + f"|{capital:.2f}"
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


class Storage:
    """Small persistence layer. Pass ``":memory:"`` as path for a throw-away database (tests)."""

    def __init__(self, path: str = "data/portfolio.db"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._create_tables()

    def _create_tables(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL, session TEXT NOT NULL, tickers TEXT NOT NULL,
                    capital REAL NOT NULL, status TEXT NOT NULL, regime TEXT NOT NULL,
                    exposure REAL NOT NULL, cvar REAL NOT NULL,
                    weights TEXT NOT NULL, notes TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS fills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL, session TEXT NOT NULL, ticker TEXT NOT NULL, side TEXT NOT NULL,
                    shares INTEGER NOT NULL, price REAL NOT NULL, fill_price REAL NOT NULL,
                    notional REAL NOT NULL, fees REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS positions (
                    session TEXT PRIMARY KEY, cash REAL NOT NULL,
                    positions TEXT NOT NULL, updated TEXT NOT NULL
                );
            """)

    # -------------------------------------------------------------- decisions
    def log_decision(self, session: str, tickers: List[str], capital: float, status: str, regime: str,
                     exposure: float, cvar: float, weights: Dict[str, float], notes: List[str]) -> None:
        """Append one risk-control decision to the audit trail."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO decisions (ts, session, tickers, capital, status, regime, exposure, cvar, weights, notes)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), session, json.dumps(tickers), capital, status,
                 regime, exposure, cvar, json.dumps(weights), json.dumps(notes)))

    def recent_decisions(self, limit: int = 20, session: Optional[str] = None) -> List[Dict[str, Any]]:
        """Most recent decisions first (optionally for one session only)."""
        query = "SELECT * FROM decisions"
        params: tuple = ()
        if session:
            query += " WHERE session = ?"
            params = (session,)
        query += " ORDER BY id DESC LIMIT ?"
        with self._lock:
            rows = self._conn.execute(query, params + (int(limit),)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["tickers"] = json.loads(d["tickers"])
            d["weights"] = json.loads(d["weights"])
            d["notes"] = json.loads(d["notes"])
            out.append(d)
        return out

    # ------------------------------------------------------------------ fills
    def log_fills(self, session: str, orders: List[Dict[str, Any]]) -> None:
        """Append executed orders."""
        if not orders:
            return
        ts = datetime.now().isoformat(timespec="seconds")
        with self._lock, self._conn:
            self._conn.executemany(
                "INSERT INTO fills (ts, session, ticker, side, shares, price, fill_price, notional, fees)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                [(ts, session, o["ticker"], o["side"], o["shares"], o["price"], o["fill_price"],
                  o["notional"], o["fees_usd"]) for o in orders])

    def recent_fills(self, limit: int = 50, session: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM fills"
        params: tuple = ()
        if session:
            query += " WHERE session = ?"
            params = (session,)
        query += " ORDER BY id DESC LIMIT ?"
        with self._lock:
            return [dict(r) for r in self._conn.execute(query, params + (int(limit),)).fetchall()]

    # -------------------------------------------------------------- positions
    def save_state(self, session: str, cash: float, positions: Dict[str, float]) -> None:
        """Persist cash and share counts so a restart resumes where it stopped."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO positions (session, cash, positions, updated) VALUES (?,?,?,?) "
                "ON CONFLICT(session) DO UPDATE SET cash=excluded.cash, positions=excluded.positions, "
                "updated=excluded.updated",
                (session, cash, json.dumps(positions), datetime.now().isoformat(timespec="seconds")))

    def load_state(self, session: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM positions WHERE session = ?", (session,)).fetchone()
        if row is None:
            return None
        return {"cash": row["cash"], "positions": json.loads(row["positions"])}

    def close(self) -> None:
        with self._lock:
            self._conn.close()
