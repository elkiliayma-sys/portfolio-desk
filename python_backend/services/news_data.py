"""News service: reads financial RSS feeds used by the macro analysis."""
import hashlib
import logging
import re
import threading
import time
from typing import Dict, List

try:
    import feedparser
except Exception:  # pragma: no cover
    feedparser = None

logger = logging.getLogger("portfolio.news")

_TAG_RE = re.compile(r"<[^>]+>")  # used to strip HTML from summaries


class NewsDataService:
    """Fetches recent headlines, with a small time-based cache."""

    def __init__(self, ttl_seconds: int = 300):
        self.ttl_seconds = ttl_seconds
        self.rss_feeds = [
            "https://search.cnbc.com/rs/search/combinedrender?source=cnbcnews&titles=true&tab=news&type=all&id=10000664&pubtime=30&output=rss",
            "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US",
        ]
        self._cache: List[Dict[str, str]] = []
        self._cache_ts = 0.0
        self._lock = threading.Lock()

    @property
    def version(self) -> str:
        """Hash of the cached headlines: changes only when the headlines themselves change."""
        with self._lock:
            titles = "|".join(a["title"] for a in self._cache)
        return hashlib.md5(titles.encode()).hexdigest()[:12]

    def fetch_latest_news(self, limit_per_feed: int = 8) -> List[Dict[str, str]]:
        """Return titles and summaries (HTML removed). Returns [] if the network is unavailable."""
        with self._lock:
            if self._cache and time.time() - self._cache_ts < self.ttl_seconds:
                return self._cache

        articles: List[Dict[str, str]] = []
        if feedparser is None:
            logger.warning("feedparser is not installed: no headlines available")
        else:
            for feed_url in self.rss_feeds:
                try:
                    parsed = feedparser.parse(feed_url, request_headers={"User-Agent": "Mozilla/5.0"})
                    for entry in parsed.entries[:limit_per_feed]:
                        summary = entry.get("summary", entry.get("description", ""))
                        articles.append({
                            "title": entry.get("title", ""),
                            "summary": _TAG_RE.sub("", summary)[:400],
                            "link": entry.get("link", ""),
                            "published": entry.get("published", ""),
                        })
                except Exception as exc:
                    logger.warning("RSS feed failed (%s): %s", feed_url[:40], exc)

        with self._lock:
            if articles:  # keep the previous cache if the new fetch came back empty
                self._cache, self._cache_ts = articles, time.time()
            return self._cache or articles


if __name__ == "__main__":
    news = NewsDataService().fetch_latest_news(limit_per_feed=2)
    print(f"{len(news)} headlines")
    if news:
        print(news[0]["title"])
