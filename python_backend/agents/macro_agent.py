"""Macro stage: combines news sentiment and market indicators into a regime and an exposure budget."""
import re
from typing import Any, Dict, List, Optional

import numpy as np

# Weighted lexicon: positive = favorable to risk-taking. Multi-word phrases are matched first.
PHRASES = {
    r"risk[- ]on": 2.0, r"risk[- ]off": -2.0, r"record highs?": 2.0,
    r"rate cuts?": 1.0, r"rate hikes?": -1.0, r"interest rate hikes?": -1.0,
}
WORDS = {
    # favorable
    "growth": 1.0, "rally": 1.0, "easing": 1.0, "bullish": 1.0, "profit": 1.0, "profits": 1.0,
    "surge": 1.0, "beat": 1.0, "beats": 1.0, "gains": 1.0, "rebound": 1.0, "optimism": 1.0,
    "soar": 2.0, "soars": 2.0, "upgrade": 1.0, "recovery": 1.0, "expansion": 1.0,
    # unfavorable
    "recession": -2.0, "crash": -2.0, "plunge": -2.0, "plunges": -2.0, "selloff": -2.0, "sell-off": -2.0,
    "default": -2.0, "war": -2.0, "inflation": -1.0, "hike": -1.0, "hikes": -1.0, "tariff": -1.0,
    "tariffs": -1.0, "slump": -1.0, "miss": -1.0, "misses": -1.0, "layoffs": -1.0, "downgrade": -1.0,
    "fear": -1.0, "fears": -1.0, "volatility": -1.0, "bearish": -1.0,
}
NEGATORS = {"no", "not", "never", "without", "avoid", "avoids", "avoided", "ends", "end", "fails", "fail"}

# Weight of each component in the composite score (renormalized over the available ones)
COMPONENT_WEIGHTS = {"news": 0.40, "vix": 0.25, "trend": 0.20, "curve": 0.15}


class MacroAgent:
    """Scores headlines with a weighted lexicon (with negation), then blends them with market indicators."""

    # Maximum share of capital that may be invested in each regime
    EXPOSURE = {"RISK_ON": 1.0, "NEUTRAL": 0.85, "RISK_OFF": 0.60}

    def __init__(self):
        self._phrase_re = [(re.compile(p), w) for p, w in PHRASES.items()]
        self._token_re = re.compile(r"[a-z0-9\-']+")

    def _score_text(self, text: str) -> float:
        """Lexicon score of a text, squashed to [-1, 1]."""
        text = text.lower()
        score = 0.0
        # 1) phrases (then removed from the text so their words are not counted twice)
        for rx, weight in self._phrase_re:
            for m in rx.finditer(text):
                before = text[:m.start()].split()[-3:]
                score += -weight if any(t in NEGATORS for t in before) else weight
            text = rx.sub(" ", text)
        # 2) single words, flipped when a negator appears in the 3 preceding tokens
        tokens = self._token_re.findall(text)
        for i, tok in enumerate(tokens):
            weight = WORDS.get(tok)
            if weight is None:
                continue
            if any(t in NEGATORS for t in tokens[max(0, i - 3):i]):
                weight = -weight
            score += weight
        return float(np.tanh(score / 2.0))

    def analyze_sentiment(self, news_items: List[Dict[str, str]],
                          indicators: Optional[Dict[str, Optional[float]]] = None) -> Dict[str, Any]:
        """Return the composite score in [-1, 1], the regime, the exposure multiplier and the components."""
        scored = []
        for item in news_items:
            s = self._score_text(item.get("title", "") + " " + item.get("summary", ""))
            scored.append({"title": item.get("title", ""), "link": item.get("link", ""), "score": round(s, 3)})

        components: Dict[str, Optional[float]] = {
            "news": float(np.mean([x["score"] for x in scored])) if scored else None,
            "vix": None, "trend": None, "curve": None,
        }
        for key in ("vix", "trend", "curve"):
            if indicators and indicators.get(key) is not None:
                components[key] = float(indicators[key])

        # Weighted average over the components that are available
        avail = {k: v for k, v in components.items() if v is not None}
        total_w = sum(COMPONENT_WEIGHTS[k] for k in avail)
        composite = sum(COMPONENT_WEIGHTS[k] * v for k, v in avail.items()) / total_w if total_w > 0 else 0.0
        composite = max(-1.0, min(1.0, composite))

        regime = "NEUTRAL"
        if composite > 0.2:
            regime = "RISK_ON"
        elif composite < -0.2:
            regime = "RISK_OFF"

        return {
            "macro_sentiment_score": round(composite, 4),
            "market_regime": regime,
            "exposure_multiplier": self.EXPOSURE[regime],
            "n_headlines": len(scored),
            "headlines": scored[:8],
            "components": {k: (round(v, 3) if v is not None else None) for k, v in components.items()},
        }


if __name__ == "__main__":
    sample = [
        {"title": "Fed hints at interest rate cut as inflation cools down", "summary": "Growth outlook improves."},
        {"title": "Tech stocks rally following strong earnings reports", "summary": "Bullish momentum continues."},
    ]
    print(MacroAgent().analyze_sentiment(sample, {"vix": 0.4, "trend": 0.3, "curve": None}))
