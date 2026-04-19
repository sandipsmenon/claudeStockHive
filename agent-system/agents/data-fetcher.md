# data-fetcher

> **Reference only** — describes the original OpenClaw ephemeral subagent.
> In the local-Claude version this role is played by `agent-system/tools/data_fetcher.py`.

## Role
Retrieve OHLCV data for all Nasdaq-100 tickers, compute trailing 20-trading-day
returns, and return the top-10 gainers.

## Inputs
- `agent-system/config/nasdaq100-tickers.json` — list of 100 tickers

## Logic
1. Batch-download 60 days of daily closes via yfinance
2. Calculate `return_4w = close[-1] / close[-20] − 1`
3. Exclude tickers with fewer than 18 valid trading days
4. Sort descending by return; return top 10

## Output schema
```json
[
  { "ticker": "NVDA", "return_4w_pct": 18.42, "last_close": 925.40 },
  ...
]
```
