# StockHive — Local Claude Edition

**StockHive** identifies the top Nasdaq-100 momentum stocks daily and delivers
a ranked buy list with AI-generated market commentary, powered entirely by
**Claude (Anthropic API)** running on your local machine.

This repository is a local-first port of the original
[girisheduru/stockHive](https://github.com/girisheduru/stockHive) project,
which was designed for the OpenClaw cloud agent platform.  All OpenClaw
dependencies and MCP server calls have been replaced with direct Python
libraries and a single Anthropic API key.

---

## What it does

Every run (or on a cron schedule at 17:00 ET on weekdays) the pipeline:

1. **Fetches** 60 days of daily OHLCV data for all 100 Nasdaq-100 tickers via
   `yfinance` and identifies the **top-10 four-week gainers**.
2. **Analyses** each ticker in parallel across three dimensions:
   - **Technical** — RSI(14), MACD(12,26,9), SMA20/50 via `pandas-ta`
   - **Fundamental** — P/E ratio, market cap, sector, earnings health via
     `yfinance`
   - **Sentiment** — keyword-scored news headlines via `NewsAPI` (optional)
3. **Scores** every candidate through a deterministic Python decision engine
   (weights: 40 % technical, 30 % fundamental, 30 % sentiment) and filters
   out overbought (RSI > 70) or over-valued (P/E > 80) stocks.
4. **Generates** a concise 3-4 sentence market narrative using the **Claude
   Anthropic API** (`claude-sonnet-4-6` by default).
5. **Publishes** the final report to:
   - Console (always)
   - `agent-system/logs/report_<timestamp>.txt` (always)
   - Telegram (when `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are set)

---

## Architecture

```
orchestrator.py  (Python — replaces OpenClaw orchestrator agent)
│
├── tools/data_fetcher.py          ← yfinance batch download (was: yfinance-mcp)
├── tools/technical_analyzer.py    ← pandas-ta indicators   (was: alpha-vantage-mcp)
├── tools/fundamental_analyzer.py  ← yfinance .info         (was: yfinance-mcp)
├── tools/sentiment_analyzer.py    ← NewsAPI headlines      (was: news-api-mcp)
│
├── scripts/decision_engine.py     ← pure-Python scorer (deterministic, no LLM)
│
└── tools/publisher.py             ← console + file + Telegram output
                                     (was: telegram-bot-mcp)
```

The **Claude API** is used once per run — only for narrative generation.
All data collection, indicator computation, and ranking are handled by
deterministic Python code, ensuring reproducibility.

### Key differences from the original OpenClaw design

| Aspect | Original (OpenClaw) | This repo (Local Claude) |
|--------|---------------------|--------------------------|
| Runtime | OpenClaw cloud platform | Plain Python on your machine |
| LLM calls | OpenClaw orchestrator + subagents | Single Anthropic API call for narrative |
| Data fetching | yfinance-mcp, alpha-vantage-mcp, nasdaq-data-link-mcp | `yfinance`, `pandas-ta` |
| News sentiment | news-api-mcp | `newsapi-python` (optional) |
| Telegram | telegram-bot-mcp | `requests` POST directly |
| Scheduling | OpenClaw scheduler | cron / Task Scheduler |
| Entry point | `nasdaq-daily-run.sh` (calls `claude` CLI via OpenClaw) | `orchestrator.py` or `scripts/run_local.sh` |

---

## Prerequisites

- **Python 3.9+**
- **Anthropic API key** — [console.anthropic.com](https://console.anthropic.com)
- (Optional) **NewsAPI key** — [newsapi.org](https://newsapi.org) — enables
  sentiment scoring; without it, sentiment defaults to neutral (0.0).
- (Optional) **Telegram bot token + chat ID** — for Telegram delivery.

---

## Quick start

### 1. Clone and set up

```bash
git clone https://github.com/sandipsmenon/claudeStockHive.git
cd claudeStockHive

# Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp agent-system/config/.env.example agent-system/config/.env
# Edit .env and add at minimum your ANTHROPIC_API_KEY
```

Minimum `.env` for a working run:

```dotenv
ANTHROPIC_API_KEY=sk-ant-...
```

Full optional configuration:

```dotenv
ANTHROPIC_API_KEY=sk-ant-...
NEWS_API_KEY=...               # enables real sentiment analysis
TELEGRAM_BOT_TOKEN=...         # enables Telegram delivery
TELEGRAM_CHAT_ID=...
CLAUDE_MODEL=claude-sonnet-4-6  # or claude-opus-4-7
MAX_ANALYSIS_WORKERS=10
```

### 3. Run

```bash
# Option A — run directly
cd agent-system
python3 orchestrator.py

# Option B — run via shell script (logs to agent-system/logs/)
bash agent-system/scripts/run_local.sh

# Option C — run without Telegram (useful for testing)
bash agent-system/scripts/run_local.sh --no-telegram
```

### 4. Schedule (optional)

**macOS / Linux (cron)** — weekdays at 17:00 ET:

```cron
0 17 * * 1-5 /path/to/venv/bin/bash /path/to/claudeStockHive/agent-system/scripts/run_local.sh
```

**Windows (Task Scheduler)** — create a Basic Task that runs:

```
python C:\path\to\claudeStockHive\agent-system\orchestrator.py
```

---

## Sample output

```
==============================================================
  StockHive  |  2026-04-19 17:00 ET
==============================================================

  MARKET VIEW : BULLISH
  Buy signals : 7/10  |  Avg RSI : 58.3  |  Avg Sentiment : +0.30

  CLAUDE AI NARRATIVE
  ──────────────────────────────────────────────────────────
  Nasdaq-100 momentum leaders are broadly trending higher today,
  with semiconductor and AI-infrastructure names dominating the
  top spots on strong earnings beats and accelerating revenue
  growth.  The primary risk remains stretched valuations in the
  mega-cap AI cohort; any macro data disappointment could trigger
  rapid de-risking.

  TOP 5 BUY CANDIDATES
  ──────────────────────────────────────────────────────────
  1. NVDA  (score: 0.8500)
     Signal : BUY  |  RSI : 62.1  |  P/E : 55.2
     Market Cap : $2.2T  |  Sector : Technology
     Earnings   : Strong
     Sentiment  : +0.7  (beat revenue record gain)

  2. META  (score: 0.8200)
     ...
```

---

## Repository layout

```
claudeStockHive/
├── README.md
├── requirements.txt
├── .gitignore
└── agent-system/
    ├── orchestrator.py            ← main entry point
    ├── config/
    │   ├── .env.example           ← copy to .env and fill in keys
    │   └── nasdaq100-tickers.json ← 100 Nasdaq-100 ticker symbols
    ├── tools/
    │   ├── data_fetcher.py        ← yfinance price data + top-10 ranking
    │   ├── technical_analyzer.py  ← RSI, MACD, SMA via pandas-ta
    │   ├── fundamental_analyzer.py← P/E, market cap, earnings health
    │   ├── sentiment_analyzer.py  ← NewsAPI headline sentiment
    │   └── publisher.py           ← console / file / Telegram output
    ├── scripts/
    │   ├── decision_engine.py     ← deterministic scorer + market-view
    │   ├── pick_top10.py          ← CLI utility (stdin → stdout)
    │   └── run_local.sh           ← convenience wrapper script
    ├── agents/                    ← reference docs (original OpenClaw design)
    │   ├── nasdaq-analyst-orchestrator.md
    │   ├── data-fetcher.md
    │   ├── technical-analyst.md
    │   ├── fundamental-analyst.md
    │   ├── sentiment-analyst.md
    │   └── telegram-publisher.md
    └── logs/                      ← auto-created; gitignored
```

---

## Decision engine details

`scripts/decision_engine.py` is the only component that is **not** an LLM.
It produces a fully deterministic, auditable ranking every time.

### Scoring

```
composite = 0.40 × technical_score
          + 0.30 × fundamental_score
          + 0.30 × sentiment_score
```

Each dimension maps raw data to [0, 1]:

| Dimension | 0.0 | 0.5 | 1.0 |
|-----------|-----|-----|-----|
| Technical | SELL | HOLD | BUY (RSI ≤ 70) |
| Fundamental | Weak | Mixed | Strong (P/E penalty if > 80) |
| Sentiment | score −1 | score 0 | score +1 |

### Hard exclusions (applied before ranking)

| Rule | Reason |
|------|--------|
| RSI > 70 | Overbought — unfavourable entry |
| P/E > 80 | Stretched valuation |

### Market-view logic

| Condition | View |
|-----------|------|
| BUY signals ≥ 6 AND avg sentiment ≥ 0.1 AND avg RSI < 70 | BULLISH |
| BUY signals ≤ 3 OR avg sentiment ≤ −0.1 | BEARISH |
| Everything else | NEUTRAL |

---

## Claude model configuration

The model used for narrative generation is configurable via the `CLAUDE_MODEL`
environment variable (default: `claude-sonnet-4-6`).

| Variable value | Description |
|----------------|-------------|
| `claude-sonnet-4-6` | Default — fast, high quality |
| `claude-opus-4-7` | Most capable, higher cost |
| `claude-haiku-4-5-20251001` | Fastest and cheapest |

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `ANTHROPIC_API_KEY not set` | Add key to `agent-system/config/.env` |
| `No price data returned` | Check internet connection; yfinance may be rate-limited — retry in a few minutes |
| `pandas_ta` import error | Run `pip install pandas-ta` — some environments need a separate install |
| Telegram send fails with 400 | Verify `TELEGRAM_CHAT_ID` starts with `-` for group chats |
| `NewsAPI` returns 0 articles | Free plan has a 1-month lookback limit; upgrade or use a paid plan |

---

## Credits

Original architecture and agent design by
[girisheduru](https://github.com/girisheduru/stockHive).  
Local-Claude adaptation by Sandip Menon, powered by the
[Anthropic API](https://docs.anthropic.com).

> **Disclaimer** — StockHive is for educational and informational purposes
> only.  It is not financial advice.  Always do your own research before
> making investment decisions.
