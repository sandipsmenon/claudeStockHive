#!/usr/bin/env python3
"""
Deterministic scoring and ranking engine for StockHive.
Weights: Technical 40%, Fundamental 30%, Sentiment 30%.
Can be imported as a module or run via stdin/stdout (JSON in → JSON out).

This is a pure Python decision engine — no LLM involved — ensuring reproducibility.
"""

import json
import sys
from typing import Dict, List


# ─── Scoring helpers ──────────────────────────────────────────────────────────

def _index(reports: List[Dict]) -> Dict[str, Dict]:
    return {r["ticker"]: r for r in reports}


def _technical_score(report: Dict) -> float:
    signal = report.get("signal", "HOLD")
    rsi = report.get("rsi", 50.0)
    if signal == "BUY" and rsi <= 70:
        return 1.0
    if signal == "SELL":
        return 0.0
    return 0.5


def _fundamental_score(report: Dict) -> float:
    health = report.get("earnings_health", "Weak")
    pe = report.get("pe_ratio")
    score = {"Strong": 1.0, "Mixed": 0.5, "Weak": 0.0}.get(health, 0.0)
    if pe and pe > 80:
        score = max(0.0, score - 0.3)
    return score


def _sentiment_score(report: Dict) -> float:
    raw = report.get("score", 0.0)  # already in [-1, +1]
    return (raw + 1.0) / 2.0       # normalise to [0, 1]


# ─── Main decision function ───────────────────────────────────────────────────

def decide(
    technical: List[Dict],
    fundamental: List[Dict],
    sentiment: List[Dict],
) -> Dict:
    tech_idx = _index(technical)
    fund_idx = _index(fundamental)
    sent_idx = _index(sentiment)

    scored: List[Dict] = []
    excluded: List[Dict] = []

    for ticker in tech_idx:
        tech = tech_idx[ticker]
        fund = fund_idx.get(ticker, {})
        sent = sent_idx.get(ticker, {})

        rsi = tech.get("rsi", 50.0)
        pe = fund.get("pe_ratio")

        # Hard exclusion rules (deterministic, not LLM)
        if rsi > 70:
            excluded.append({"ticker": ticker, "reason": f"Overbought (RSI={rsi:.1f})"})
            continue
        if pe and pe > 80:
            excluded.append({"ticker": ticker, "reason": f"Stretched valuation (P/E={pe:.1f})"})
            continue

        t = _technical_score(tech)
        f = _fundamental_score(fund)
        s = _sentiment_score(sent)
        composite = round(0.4 * t + 0.3 * f + 0.3 * s, 4)

        scored.append(
            {
                "ticker": ticker,
                "composite_score": composite,
                "technical_score": round(t, 4),
                "fundamental_score": round(f, 4),
                "sentiment_score": round(s, 4),
                "signal": tech.get("signal", "HOLD"),
                "rsi": rsi,
                "pe_ratio": pe,
                "sector": fund.get("sector", "Unknown"),
                "earnings_health": fund.get("earnings_health", "Weak"),
                "sentiment_raw": sent.get("score", 0.0),
                "top_theme": sent.get("top_theme", ""),
                "note": tech.get("note", ""),
            }
        )

    scored.sort(key=lambda x: x["composite_score"], reverse=True)
    top5 = scored[:5]

    # Market view
    buy_count = sum(1 for t in technical if t.get("signal") == "BUY")
    avg_sentiment = (
        sum(s.get("score", 0.0) for s in sentiment) / len(sentiment)
        if sentiment else 0.0
    )
    avg_rsi = (
        sum(t.get("rsi", 50.0) for t in technical) / len(technical)
        if technical else 50.0
    )

    if buy_count >= 6 and avg_sentiment >= 0.1 and avg_rsi < 70:
        market_view = "BULLISH"
    elif buy_count <= 3 or avg_sentiment <= -0.1:
        market_view = "BEARISH"
    else:
        market_view = "NEUTRAL"

    return {
        "market_view": market_view,
        "top5": top5,
        "excluded": excluded,
        "stats": {
            "buy_signals": buy_count,
            "avg_sentiment": round(avg_sentiment, 2),
            "avg_rsi": round(avg_rsi, 1),
        },
    }


# ─── CLI entry point (stdin → stdout) ────────────────────────────────────────

def main() -> None:
    data = json.load(sys.stdin)
    result = decide(
        data.get("technical", []),
        data.get("fundamental", []),
        data.get("sentiment", []),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
