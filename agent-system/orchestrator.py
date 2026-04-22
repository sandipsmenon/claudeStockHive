#!/usr/bin/env python3
"""
StockHive — single-stock analyser.

Usage:
    python orchestrator.py <TICKER>
    python orchestrator.py AAPL
    python orchestrator.py NVDA

Pipeline:
  1. Run technical, fundamental, and sentiment analysis in parallel
  2. Score and produce a BUY / SELL / HOLD recommendation
  3. Generate a data-driven market narrative (no external AI API)
  4. Publish report to console + log file (+ Telegram if configured)
"""

import concurrent.futures
import os
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

load_dotenv(dotenv_path=ROOT / "config" / ".env")

from tools.technical_analyzer import analyze_ticker as tech_analyze
from tools.fundamental_analyzer import analyze_ticker as fund_analyze
from tools.sentiment_analyzer import analyze_ticker as sent_analyze
from tools.publisher import publish_single_report

MAX_WORKERS = int(os.environ.get("MAX_ANALYSIS_WORKERS", "3"))


def _banner(msg: str) -> None:
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}]  {msg}")


# ─── Scoring ──────────────────────────────────────────────────────────────────

def _score(tech: dict, fund: dict, sent: dict) -> dict:
    """
    Compute composite score (0–1) and BUY / SELL / HOLD recommendation.
    Weights: Technical 40%, Fundamental 30%, Sentiment 30%.
    """
    rsi = tech.get("rsi", 50.0)
    pe  = fund.get("pe_ratio")

    # Technical score
    signal = tech.get("signal", "HOLD")
    if signal == "BUY" and rsi <= 70:
        t_score = 1.0
    elif signal == "SELL":
        t_score = 0.0
    else:
        t_score = 0.5

    # Fundamental score
    health = fund.get("earnings_health", "Weak")
    f_score = {"Strong": 1.0, "Mixed": 0.5, "Weak": 0.0}.get(health, 0.0)
    if pe and pe > 80:
        f_score = max(0.0, f_score - 0.3)

    # Sentiment score (raw is [-1, +1] → normalise to [0, 1])
    s_score = (sent.get("score", 0.0) + 1.0) / 2.0

    composite = round(0.4 * t_score + 0.3 * f_score + 0.3 * s_score, 4)

    # Exclusion flags (shown as warnings, don't block the report)
    flags = []
    if rsi > 70:
        flags.append("Overbought (RSI > 70)")
    if pe and pe > 80:
        flags.append(f"Stretched valuation (P/E={pe:.1f})")

    # Recommendation
    if flags:
        recommendation = "HOLD"
        confidence = "LOW"
    elif composite >= 0.65:
        recommendation = "BUY"
        confidence = "HIGH" if composite >= 0.75 else "MEDIUM"
    elif composite <= 0.35:
        recommendation = "SELL"
        confidence = "HIGH" if composite <= 0.25 else "MEDIUM"
    else:
        recommendation = "HOLD"
        confidence = "MEDIUM" if 0.45 <= composite <= 0.55 else "LOW"

    return {
        "composite":      composite,
        "t_score":        round(t_score, 4),
        "f_score":        round(f_score, 4),
        "s_score":        round(s_score, 4),
        "recommendation": recommendation,
        "confidence":     confidence,
        "flags":          flags,
    }


# ─── Narrative ────────────────────────────────────────────────────────────────

def _narrative(ticker: str, score: dict, tech: dict, fund: dict, sent: dict) -> str:
    rec   = score["recommendation"]
    conf  = score["confidence"]
    comp  = score["composite"]
    rsi   = tech.get("rsi", 50.0)
    macd  = tech.get("macd_hist", 0.0)
    sent_raw = sent.get("score", 0.0)
    sector   = fund.get("sector", "its sector")
    earnings = fund.get("earnings_health", "mixed").lower()
    flags    = score.get("flags", [])

    # Sentence 1 — recommendation summary
    tone = {
        "BUY":  f"{ticker} presents a {conf.lower()}-confidence BUY opportunity with a composite score of {comp:.2f}.",
        "SELL": f"{ticker} shows a {conf.lower()}-confidence SELL signal with a composite score of {comp:.2f}.",
        "HOLD": f"{ticker} returns a HOLD — the data does not yet support a clear directional trade (score: {comp:.2f}).",
    }
    s1 = tone[rec]

    # Sentence 2 — technical colour
    if rsi > 65:
        rsi_note = f"RSI of {rsi:.1f} is elevated, suggesting momentum may be stretched"
    elif rsi < 40:
        rsi_note = f"RSI of {rsi:.1f} is depressed, hinting at potential oversold conditions"
    else:
        rsi_note = f"RSI of {rsi:.1f} sits in healthy territory"
    macd_note = "a bullish MACD histogram" if macd > 0 else "a bearish MACD histogram"
    s2 = f"Technically, {rsi_note}, supported by {macd_note} ({macd:+.4f})."

    # Sentence 3 — fundamental / sector
    s3 = (
        f"On fundamentals, {ticker} operates in {sector} with {earnings} earnings momentum."
    )

    # Sentence 4 — sentiment
    if sent_raw > 0.1:
        sent_note = f"positive news sentiment ({sent_raw:+.2f})"
    elif sent_raw < -0.1:
        sent_note = f"negative news sentiment ({sent_raw:+.2f})"
    else:
        sent_note = f"neutral news flow ({sent_raw:+.2f})"
    theme = sent.get("top_theme", "")
    theme_str = f" — dominant theme: \"{theme}\"" if theme and theme not in ("mixed signals", "Insufficient coverage", "No recent headlines") else ""
    s4 = f"News sentiment is {sent_note}{theme_str}."

    # Sentence 5 — risk / flags
    if flags:
        s5 = f"Caution: {'; '.join(flags)} — approach with reduced position sizing."
    elif rec == "BUY" and rsi > 60:
        s5 = "Key risk: elevated RSI leaves the stock vulnerable to a pullback on any negative catalyst."
    elif rec == "SELL":
        s5 = "Key risk: monitor for a reversal if sentiment or fundamentals improve materially."
    else:
        s5 = "Watch for a decisive break above SMA50 or improvement in earnings signals to shift the view."

    return f"{s1} {s2} {s3} {s4} {s5}"


# ─── Main pipeline ────────────────────────────────────────────────────────────

def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        print("\nUsage:  python orchestrator.py <TICKER>")
        print("Example: python orchestrator.py AAPL")
        sys.exit(1)

    ticker = sys.argv[1].upper().strip()

    print("\n" + "=" * 62)
    print(f"  StockHive  |  {ticker}  |  {datetime.now().strftime('%Y-%m-%d %H:%M ET')}")
    print("=" * 62)

    # Step 1 — Parallel analysis
    _banner(f"Step 1/3  Analysing {ticker} (technical / fundamental / sentiment) …")
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        t_fut = pool.submit(tech_analyze, ticker)
        f_fut = pool.submit(fund_analyze, ticker)
        s_fut = pool.submit(sent_analyze, ticker)
        tech = t_fut.result()
        fund = f_fut.result()
        sent = s_fut.result()

    src = tech.get("source", "yfinance")
    print(f"  Technical  : signal={tech['signal']}, RSI={tech['rsi']:.1f}, MACD={tech['macd_hist']:+.4f}  [{src}]")
    print(f"  Fundamental: P/E={tech.get('pe_ratio') or fund.get('pe_ratio') or 'N/A'}, "
          f"earnings={fund.get('earnings_health', 'N/A')}, sector={fund.get('sector', 'N/A')}")
    print(f"  Sentiment  : score={sent.get('score', 0.0):+.2f}, headlines={sent.get('n_headlines', 0)}")

    # Step 2 — Score + recommendation
    _banner("Step 2/3  Scoring …")
    score = _score(tech, fund, sent)
    print(f"  Composite score : {score['composite']:.4f}")
    print(f"  Recommendation  : {score['recommendation']}  ({score['confidence']} confidence)")
    if score["flags"]:
        for f in score["flags"]:
            print(f"  ⚠  {f}")

    # Step 3 — Narrative + publish
    _banner("Step 3/3  Generating narrative and publishing report …\n")
    narrative = _narrative(ticker, score, tech, fund, sent)
    publish_single_report(ticker, score, tech, fund, sent, narrative)


if __name__ == "__main__":
    main()
