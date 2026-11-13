import os
import tempfile

from python_backend.services.security import ConnectionCounter, SlidingWindowLimiter
from python_backend.services.storage import Storage, session_id


def test_session_id_ignores_order_but_not_amount():
    assert session_id(["A", "B"], 1000) == session_id(["B", "A"], 1000)
    assert session_id(["A", "B"], 1000) != session_id(["A", "B"], 2000)


def test_decisions_and_fills_roundtrip():
    st = Storage(":memory:")
    st.log_decision("s1", ["AAPL"], 1000.0, "APPROVED", "NEUTRAL", 0.85, 0.02, {"AAPL": 0.85}, ["ok"])
    st.log_decision("s2", ["MSFT"], 1000.0, "ADJUSTED", "RISK_OFF", 0.5, 0.04, {"MSFT": 0.5}, [])
    d = st.recent_decisions(10)
    assert [x["session"] for x in d] == ["s2", "s1"] and d[1]["weights"] == {"AAPL": 0.85}
    assert len(st.recent_decisions(10, "s1")) == 1
    st.log_fills("s1", [{"ticker": "AAPL", "side": "BUY", "shares": 3, "price": 10.0, "fill_price": 10.01,
                         "notional": 30.0, "fees_usd": 0.1}])
    assert st.recent_fills(5)[0]["shares"] == 3


def test_state_survives_a_restart():
    path = os.path.join(tempfile.mkdtemp(), "t.db")
    first = Storage(path)
    first.save_state("s", 1234.5, {"AAPL": 10})
    first.save_state("s", 999.0, {"AAPL": 12})           # upsert
    first.close()
    again = Storage(path).load_state("s")
    assert again == {"cash": 999.0, "positions": {"AAPL": 12}}
    assert Storage(":memory:").load_state("missing") is None


def test_rate_limiter_blocks_then_recovers():
    lim = SlidingWindowLimiter(3, 60.0)
    assert [lim.allow("ip", now=t) for t in (0, 1, 2)] == [True] * 3
    assert lim.allow("ip", now=3) is False and lim.allow("other", now=3) is True
    assert lim.allow("ip", now=61) is True                 # the window moved on


def test_connection_counter():
    c = ConnectionCounter(2)
    assert c.acquire("a") and c.acquire("a") and not c.acquire("a")
    c.release("a")
    assert c.acquire("a")


def test_news_version_depends_on_the_headlines_not_on_the_fetch_time():
    from python_backend.services.news_data import NewsDataService
    news = NewsDataService()
    news._cache = [{"title": "A"}, {"title": "B"}]
    v1 = news.version
    news._cache_ts = 12345.0                       # a new fetch time with the same headlines
    assert news.version == v1
    news._cache = [{"title": "A"}, {"title": "C"}]
    assert news.version != v1
