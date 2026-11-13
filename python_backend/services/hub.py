"""Shared pipeline sessions.

Every distinct (assets, amount) configuration has ONE orchestrator shared by all the clients that look at it.
The pipeline therefore runs once per configuration (not once per browser tab), and only when the data changed.
"""
import threading
import time
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional, Tuple

from python_backend.agents.workflow import PortfolioOrchestrator
from python_backend.services.market_data import sanitize_tickers
from python_backend.services.storage import Storage, session_id


class Session:
    """One shared orchestrator and its latest result."""

    def __init__(self, key: str, orchestrator: PortfolioOrchestrator):
        self.key = key
        self.orch = orchestrator
        self.lock = threading.Lock()          # serializes the (slow) refresh of this session
        self.version: Optional[str] = None
        self.result: Optional[Dict[str, Any]] = None
        self.last_used = time.monotonic()


class PipelineHub:
    """Keeps at most `max_sessions` sessions in memory (least recently used are evicted)."""

    def __init__(self, max_sessions: int = 32, storage: Optional[Storage] = None,
                 factory: Optional[Callable[..., PortfolioOrchestrator]] = None, max_tickers: int = 20):
        self.max_sessions = max_sessions
        self.storage = storage
        self.max_tickers = max_tickers
        self._factory = factory or PortfolioOrchestrator
        self._sessions: "OrderedDict[str, Session]" = OrderedDict()
        self._lock = threading.Lock()

    def get_session(self, tickers: List[str], capital: Optional[float]) -> Session:
        """Return the shared session for this configuration (created on first use)."""
        clean = sanitize_tickers(tickers, self.max_tickers)
        cap = PortfolioOrchestrator._clean_capital(capital)
        key = session_id(clean, cap)
        with self._lock:
            sess = self._sessions.get(key)
            if sess is None:
                sess = Session(key, self._factory(clean, cap, storage=self.storage))
                self._sessions[key] = sess
                while len(self._sessions) > self.max_sessions:   # evict the least recently used
                    self._sessions.popitem(last=False)
            else:
                self._sessions.move_to_end(key)
            sess.last_used = time.monotonic()
            return sess

    @staticmethod
    def refresh(session: Session) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Recompute the session if its data changed. Returns the (version, latest result) of the session.

        Blocking call: run it in a worker thread. If another client is already refreshing the same
        session, this call waits for it and then simply returns the fresh result (no duplicate work).
        """
        with session.lock:
            version, result = session.orch.run_if_changed()
            if result is not None:
                session.version, session.result = version, result
            return session.version, session.result

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)
