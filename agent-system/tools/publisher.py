"""
Formats and publishes the StockHive single-stock report.
Output channels: console, timestamped log file, and optional Telegram.
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional


def _fmt_cap(cap: Optional[int]) -> str:
    if cap is None:
        return "N/A"
    if cap >= 1e12:
        return f"${cap/1e12:.1f}T"
    if cap >= 1e9:
        return f"${cap/1e9:.1f}B"
    return f"${cap/1e6:.0f}M"


def _rsi_label(rsi: float) -> str:
    if rsi > 70:
        return "Overbought"
    if rsi > 60:
        return "Elevated"
    if rsi < 30:
        return "Oversold"
    if rsi < 40:
        return "Depressed"
    return "Healthy"


def format_single_report(
    ticker: str,
    score: Dict,
    tech: Dict,
    fund: Dict,
    sent: Dict,
    narrative: str,
) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M ET")
    rec   = score["recommendation"]
    conf  = score["confidence"]
    comp  = score["composite"]
    flags = score.get("flags", [])

    rsi        = tech.get("rsi", 0.0)
    macd_hist  = tech.get("macd_hist", 0.0)
    sma20      = tech.get("sma20", 0.0)
    sma50      = tech.get("sma50", 0.0)
    last_close = tech.get("last_close", 0.0)
    signal     = tech.get("signal", "HOLD")
    tech_note  = tech.get("note", "")
    src        = tech.get("source", "yfinance")

    pe         = fund.get("pe_ratio")
    market_cap = fund.get("market_cap")
    sector     = fund.get("sector", "N/A")
    industry   = fund.get("industry", "N/A")
    earnings   = fund.get("earnings_health", "N/A")
    fund_note  = fund.get("note", "")

    sent_score  = sent.get("score", 0.0)
    sent_theme  = sent.get("top_theme", "N/A")
    n_headlines = sent.get("n_headlines", 0)

    sep  = "=" * 62
    dash = "  " + "-" * 58

    lines = [
        sep,
        f"  STOCKHIVE  |  {ticker}  |  {now}",
        sep,
        "",
        f"  RECOMMENDATION : {rec}",
        f"  Confidence      : {conf}",
        f"  Composite score : {comp:.4f}",
    ]

    if flags:
        lines.append("")
        for flag in flags:
            lines.append(f"  ⚠  WARNING: {flag}")

    lines += [
        "",
        f"  TECHNICAL ANALYSIS  [data source: {src}]",
        dash,
        f"  Signal      : {signal}" + (f"  ({tech_note})" if tech_note else ""),
        f"  RSI (14)    : {rsi:.2f}   [{_rsi_label(rsi)}]",
        f"  MACD Hist   : {macd_hist:+.4f}  [{'Bullish' if macd_hist > 0 else 'Bearish'} crossover]",
        f"  SMA 20      : ${sma20:.2f}",
        f"  SMA 50      : ${sma50:.2f}",
        f"  Last Close  : ${last_close:.2f}",
        f"  vs SMA50    : {'Above ✓' if last_close > sma50 else 'Below ✗'}",
        "",
        "  FUNDAMENTAL SNAPSHOT",
        dash,
        f"  P/E Ratio   : {pe if pe is not None else 'N/A'}",
        f"  Market Cap  : {_fmt_cap(market_cap)}",
        f"  Sector      : {sector}",
        f"  Industry    : {industry}",
        f"  Earnings    : {earnings}" + (f"  ({fund_note})" if fund_note else ""),
        "",
        f"  SENTIMENT   [7-day news, {n_headlines} headlines]",
        dash,
        f"  Score       : {sent_score:+.2f}",
        f"  Theme       : {sent_theme}",
        "",
        "  MARKET NARRATIVE",
        dash,
    ]

    for ln in narrative.strip().splitlines():
        lines.append(f"  {ln}")

    lines += [
        "",
        "  SCORING BREAKDOWN",
        dash,
        f"  Technical   : {score['t_score']:.3f} × 40% = {score['t_score'] * 0.4:.4f}",
        f"  Fundamental : {score['f_score']:.3f} × 30% = {score['f_score'] * 0.3:.4f}",
        f"  Sentiment   : {score['s_score']:.3f} × 30% = {score['s_score'] * 0.3:.4f}",
        "  " + "─" * 42,
        f"  Composite   : {comp:.4f}   →   {rec}  ({conf} confidence)",
        "",
        sep,
        "",
    ]

    return "\n".join(lines)


def publish_single_report(
    ticker: str,
    score: Dict,
    tech: Dict,
    fund: Dict,
    sent: Dict,
    narrative: str,
) -> None:
    report = format_single_report(ticker, score, tech, fund, sent, narrative)

    # Always print to console
    print(report)

    # Save to log file
    log_dir = Path(__file__).parents[1] / "logs"
    log_dir.mkdir(exist_ok=True)
    fname = log_dir / f"{ticker}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    fname.write_text(report)
    print(f"  Report saved → {fname}")

    # Telegram (optional)
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id   = os.environ.get("TELEGRAM_CHAT_ID", "")
    if bot_token and chat_id:
        _send_telegram(report, bot_token, chat_id)


def _send_telegram(report: str, token: str, chat_id: str) -> None:
    try:
        import requests

        text = report[:4000] if len(report) > 4000 else report
        url  = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": f"```\n{text}\n```",
            "parse_mode": "MarkdownV2",
            "disable_web_page_preview": True,
        }
        resp = requests.post(url, json=payload, timeout=15)
        if resp.status_code == 200:
            print("  Telegram message sent.")
        else:
            print(f"  Telegram send failed: {resp.status_code} {resp.text[:200]}")
    except Exception as exc:
        print(f"  Telegram publish error: {exc}")
