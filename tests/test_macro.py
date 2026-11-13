from python_backend.agents.macro_agent import MacroAgent

A = MacroAgent()


def _score(title):
    return A._score_text(title)


def test_whole_words_only():
    assert _score("New software warrant filed") == 0.0           # 'war' inside other words must not count


def test_phrases_and_regime_words():
    assert _score("Markets turn risk-off as fear grows") < 0
    assert _score("Stocks hit record highs as rate cuts loom") > 0


def test_negation_flips_the_meaning():
    assert _score("Recession fears surge") < 0
    assert _score("No recession in sight") > 0


def test_generic_word_risk_is_not_bearish():
    assert _score("Investors take on more risk") == 0.0


def test_composite_uses_news_and_indicators():
    news = [{"title": "Stocks rally on strong growth", "summary": ""}]
    out = A.analyze_sentiment(news, {"vix": 0.8, "trend": 0.7, "curve": 0.5})
    assert out["market_regime"] == "RISK_ON" and out["exposure_multiplier"] == 1.0
    assert set(out["components"]) == {"news", "vix", "trend", "curve"}


def test_bad_indicators_can_outweigh_neutral_news():
    out = A.analyze_sentiment([], {"vix": -0.9, "trend": -0.8, "curve": -0.7})
    assert out["market_regime"] == "RISK_OFF" and out["exposure_multiplier"] == 0.6


def test_no_data_at_all_is_neutral():
    out = A.analyze_sentiment([], None)
    assert out["market_regime"] == "NEUTRAL" and out["macro_sentiment_score"] == 0.0
