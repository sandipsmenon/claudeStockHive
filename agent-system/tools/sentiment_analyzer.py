"""
Generates a sentiment score [-1, +1] for a ticker from recent news headlines.
Uses NewsAPI when NEWS_API_KEY is set; falls back to zero-score neutral otherwise.
Mirrors the sentiment-analyst subagent / sentiment-analyzer skill from the OpenClaw design.
"""

import os
import warnings
from datetime import datetime, timedelta
from typing import Dict, List

warnings.filterwarnings("ignore")

POSITIVE_TERMS = [
    "beat", "surge", "upgrade", "record", "gain", "growth", "strong",
    "buy", "bullish", "outperform", "raise", "exceed", "partnership",
    "breakout", "rally", "expand", "revenue", "profit", "win",
]
NEGATIVE_TERMS = [
    "miss", "drop", "downgrade", "investigation", "warn", "loss",
    "decline", "bearish", "underperform", "cut", "recall", "layoff",
    "lawsuit", "fraud", "fine", "penalty", "disappointing",
]


def _score_headline(text: str) -> float:
    lower = text.lower()
    pos = sum(1 for w in POSITIVE_TERMS if w in lower)
    neg = sum(1 for w in NEGATIVE_TERMS if w in lower)
    if pos + neg == 0:
        return 0.0
    return (pos - neg) / (pos + neg)


def analyze_ticker(ticker: str) -> Dict:
    api_key = os.environ.get("NEWS_API_KEY", "")

    headlines: List[str] = []

    if api_key:
        try:
            from newsapi import NewsApiClient

            client = NewsApiClient(api_key=api_key)
            from_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
            response = client.get_everything(
                q=f'"{ticker}" stock',
                language="en",
                sort_by="publishedAt",
                page_size=10,
                from_param=from_date,
            )
            for article in response.get("articles", []):
                title = article.get("title") or ""
                desc = article.get("description") or ""
                headlines.append(f"{title} {desc}")
        except Exception:
            pass  # fall through to neutral

    if len(headlines) < 3:
        return {
            "ticker": ticker,
            "score": 0.0,
            "top_theme": "Insufficient coverage" if not api_key else "No recent headlines",
            "n_headlines": len(headlines),
        }

    scores = [_score_headline(h) for h in headlines]
    avg_score = sum(scores) / len(scores)

    # Simple dominant theme extraction (most common positive/negative term)
    all_text = " ".join(headlines).lower()
    pos_hits = [(w, all_text.count(w)) for w in POSITIVE_TERMS if all_text.count(w) > 0]
    neg_hits = [(w, all_text.count(w)) for w in NEGATIVE_TERMS if all_text.count(w) > 0]
    all_hits = sorted(pos_hits + neg_hits, key=lambda x: x[1], reverse=True)
    top_theme = " ".join(w for w, _ in all_hits[:3]) if all_hits else "mixed signals"

    return {
        "ticker": ticker,
        "score": round(avg_score, 1),
        "top_theme": top_theme,
        "n_headlines": len(headlines),
    }
