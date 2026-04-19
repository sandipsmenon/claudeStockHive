"""
Formats the final StockHive report and publishes it to console, file, and/or Telegram.
Mirrors the telegram-publisher subagent / telegram-formatter skill from the OpenClaw design.
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


def _fmt_cap(cap: Optional[int]) -> str:
    if cap is None:
        return "N/A"
    if cap >= 1e12:
        return f"${cap/1e12:.1f}T"
    if cap >= 1e9:
        return f"${cap/1e9:.1f}B"
    return f"${cap/1e6:.0f}M"


def format_report(
    decisions: Dict,
    top10: List[Dict],
    tech_results: List[Dict],
    fund_results: List[Dict],
    sent_results: List[Dict],
    narrative: str,
) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M ET")
    mv = decisions["market_view"]
    stats = decisions.get("stats", {})

    lines = [
        "=" * 62,
        f"  STOCKHIVE DAILY REPORT  |  {now}",
        "=" * 62,
        "",
        f"  MARKET VIEW : {mv}",
        f"  Buy signals : {stats.get('buy_signals', 0)}/10  |  "
        f"Avg RSI : {stats.get('avg_rsi', 0):.1f}  |  "
        f"Avg Sentiment : {stats.get('avg_sentiment', 0):+.2f}",
        "",
        "  CLAUDE AI NARRATIVE",
        "  " + "-" * 58,
    ]
    for ln in narrative.strip().splitlines():
        lines.append(f"  {ln}")

    lines += [
        "",
        "  TOP 5 BUY CANDIDATES",
        "  " + "-" * 58,
    ]

    fund_idx = {r["ticker"]: r for r in fund_results}
    sent_idx = {r["ticker"]: r for r in sent_results}

    for i, pick in enumerate(decisions["top5"], 1):
        t = pick["ticker"]
        fund = fund_idx.get(t, {})
        sent = sent_idx.get(t, {})
        pe_str = f"{pick.get('pe_ratio', 'N/A')}" if pick.get("pe_ratio") else "N/A"
        cap_str = _fmt_cap(fund.get("market_cap"))
        lines += [
            f"  {i}. {t}  (score: {pick['composite_score']:.3f})",
            f"     Signal : {pick['signal']}  |  RSI : {pick.get('rsi', 'N/A'):.1f}  |  P/E : {pe_str}",
            f"     Market Cap : {cap_str}  |  Sector : {pick.get('sector', 'N/A')}",
            f"     Earnings   : {pick.get('earnings_health', 'N/A')}",
            f"     Sentiment  : {sent.get('score', 0.0):+.1f}  ({sent.get('top_theme', 'N/A')})",
        ]
        if pick.get("note"):
            lines.append(f"     Note       : {pick['note']}")
        lines.append("")

    if decisions.get("excluded"):
        lines += ["  EXCLUDED (filtered by rules)", "  " + "-" * 58]
        for ex in decisions["excluded"]:
            lines.append(f"  - {ex['ticker']}: {ex['reason']}")
        lines.append("")

    lines += [
        "  TOP 10 GAINERS (4-WEEK WINDOW)",
        "  " + "-" * 58,
    ]
    for entry in top10:
        lines.append(
            f"  {entry['ticker']:6s}  {entry['return_4w_pct']:+.2f}%  (close ${entry['last_close']:.2f})"
        )

    lines += ["", "=" * 62, ""]
    return "\n".join(lines)


def publish_report(
    decisions: Dict,
    top10: List[Dict],
    tech_results: List[Dict],
    fund_results: List[Dict],
    sent_results: List[Dict],
    narrative: str,
) -> None:
    report = format_report(decisions, top10, tech_results, fund_results, sent_results, narrative)

    # Always print to console
    print(report)

    # Save to file
    log_dir = Path(__file__).parents[1] / "logs"
    log_dir.mkdir(exist_ok=True)
    fname = log_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    fname.write_text(report)
    print(f"  Report saved to: {fname}")

    # Telegram (optional)
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if bot_token and chat_id:
        _send_telegram(report, bot_token, chat_id)


def _send_telegram(report: str, token: str, chat_id: str) -> None:
    try:
        import requests

        # Telegram markdown: truncate if needed
        text = report[:4000] if len(report) > 4000 else report
        url = f"https://api.telegram.org/bot{token}/sendMessage"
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
