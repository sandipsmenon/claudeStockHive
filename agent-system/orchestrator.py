#!/usr/bin/env python3
"""
StockHive Local Orchestrator — replaces the OpenClaw agent runtime.

Pipeline:
  1. Fetch Nasdaq-100 price history → identify top-10 four-week gainers
  2. Run technical, fundamental, and sentiment analysis in parallel
  3. Run the deterministic decision engine → market view + top-5 picks
  4. Ask Claude to generate a concise market narrative
  5. Publish report to console + log file (+ Telegram if configured)
"""

import concurrent.futures
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

# ─── Bootstrap path so sub-modules resolve correctly ─────────────────────────
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

load_dotenv(dotenv_path=ROOT / "config" / ".env")

from tools.data_fetcher import get_top10_gainers
from tools.technical_analyzer import analyze_ticker as tech_analyze
from tools.fundamental_analyzer import analyze_ticker as fund_analyze
from tools.sentiment_analyzer import analyze_ticker as sent_analyze
from tools.publisher import publish_report
from scripts.decision_engine import decide


# ─── Config ───────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")
MAX_WORKERS = int(os.environ.get("MAX_ANALYSIS_WORKERS", "10"))


def _banner(msg: str) -> None:
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}]  {msg}")


# ─── Claude narrative ─────────────────────────────────────────────────────────

def _generate_narrative(decisions: dict, tech: list, fund: list, sent: list) -> str:
    if not ANTHROPIC_API_KEY:
        return (
            "Claude narrative skipped — ANTHROPIC_API_KEY not set.\n"
            "Add it to agent-system/config/.env to enable AI commentary."
        )
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        prompt = f"""You are a professional equity analyst.  Based on the quantitative data below,
write a concise market commentary (3-4 sentences max) covering:
1. Overall market tone for Nasdaq-100 leaders today
2. Key themes driving the top picks
3. One notable risk to watch

Market view: {decisions['market_view']}
Stats: {json.dumps(decisions['stats'])}
Top 5 picks (composite scores): {json.dumps([{{
    'ticker': p['ticker'],
    'score': p['composite_score'],
    'signal': p['signal'],
    'rsi': p['rsi'],
    'pe': p.get('pe_ratio'),
    'earnings': p.get('earnings_health'),
    'sector': p.get('sector'),
    'sentiment': p.get('sentiment_raw'),
    'theme': p.get('top_theme'),
}} for p in decisions['top5']], indent=2)}

Be data-driven and concise.  No bullet points — flowing prose only."""

        message = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text.strip()

    except Exception as exc:
        return f"Claude narrative unavailable: {exc}"


# ─── Main pipeline ────────────────────────────────────────────────────────────

def main() -> None:
    print("\n" + "=" * 62)
    print(f"  StockHive  |  {datetime.now().strftime('%Y-%m-%d %H:%M ET')}")
    print("=" * 62)

    # Step 1 — Data fetching
    _banner("Step 1/5  Fetching Nasdaq-100 price data …")
    top10 = get_top10_gainers()
    if not top10:
        print("  ERROR: No price data returned.  Check network / yfinance.")
        sys.exit(1)
    tickers = [t["ticker"] for t in top10]
    print(f"  Top-10 gainers: {', '.join(tickers)}")

    # Step 2 — Parallel analysis
    _banner("Step 2/5  Running parallel technical / fundamental / sentiment analysis …")
    tech_results, fund_results, sent_results = [], [], []

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        tech_futs = {pool.submit(tech_analyze, t): t for t in tickers}
        fund_futs = {pool.submit(fund_analyze, t): t for t in tickers}
        sent_futs = {pool.submit(sent_analyze, t): t for t in tickers}

        for fut in concurrent.futures.as_completed(tech_futs):
            try:
                tech_results.append(fut.result())
            except Exception as e:
                print(f"  WARN: technical error for {tech_futs[fut]}: {e}")

        for fut in concurrent.futures.as_completed(fund_futs):
            try:
                fund_results.append(fut.result())
            except Exception as e:
                print(f"  WARN: fundamental error for {fund_futs[fut]}: {e}")

        for fut in concurrent.futures.as_completed(sent_futs):
            try:
                sent_results.append(fut.result())
            except Exception as e:
                print(f"  WARN: sentiment error for {sent_futs[fut]}: {e}")

    print(f"  Completed: {len(tech_results)} technical, {len(fund_results)} fundamental, "
          f"{len(sent_results)} sentiment")

    # Step 3 — Decision engine
    _banner("Step 3/5  Running decision engine …")
    decisions = decide(tech_results, fund_results, sent_results)
    print(f"  Market view : {decisions['market_view']}")
    print(f"  Top 5 picks : {', '.join(p['ticker'] for p in decisions['top5'])}")

    # Step 4 — Claude narrative
    _banner("Step 4/5  Generating Claude AI narrative …")
    narrative = _generate_narrative(decisions, tech_results, fund_results, sent_results)
    print(f"  Narrative ready ({len(narrative)} chars)")

    # Step 5 — Publish
    _banner("Step 5/5  Publishing report …\n")
    publish_report(decisions, top10, tech_results, fund_results, sent_results, narrative)


if __name__ == "__main__":
    main()
