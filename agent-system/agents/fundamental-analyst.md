# fundamental-analyst

> **Reference only** — describes the original OpenClaw ephemeral subagent.
> In the local-Claude version this role is played by `agent-system/tools/fundamental_analyzer.py`.

## Role
Retrieve key financial metrics and classify earnings health for each ticker.

## Data retrieved (via yfinance)
- Trailing / forward P/E ratio
- Market capitalisation
- Sector and industry
- Latest quarterly EPS (actual vs estimate)
- Revenue YoY growth

## Earnings health classification
| Condition | Classification |
|-----------|---------------|
| EPS beat > 5 % AND revenue growth > 0 | Strong |
| Only one condition met                 | Mixed  |
| Both negative / unavailable            | Weak   |

## Flags
- `stretched: true` when P/E > 80

## Output schema
```json
{
  "ticker": "NVDA",
  "pe_ratio": 55.2,
  "market_cap": 2200000000000,
  "sector": "Technology",
  "industry": "Semiconductors",
  "earnings_health": "Strong",
  "stretched": false,
  "note": "EPS beat 12.0%, revenue +85.0% YoY"
}
```
