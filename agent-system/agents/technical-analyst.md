# technical-analyst

> **Reference only** — describes the original OpenClaw ephemeral subagent.
> In the local-Claude version this role is played by `agent-system/tools/technical_analyzer.py`.

## Role
Compute momentum and trend indicators for each of the top-10 tickers.

## Indicators
| Indicator | Parameters   |
|-----------|-------------|
| RSI       | 14-period   |
| MACD      | 12, 26, 9   |
| SMA       | 20 and 50   |

## Signal logic
| Condition | Signal |
|-----------|--------|
| Close > SMA50 AND MACD histogram > 0 AND RSI 40–70 | BUY  |
| Close < SMA50 AND MACD histogram < 0               | SELL |
| RSI > 70                                           | HOLD (overbought flag) |
| Everything else                                    | HOLD |

## Output schema
```json
{
  "ticker": "NVDA",
  "rsi": 62.5,
  "macd_hist": 0.45,
  "sma20": 875.30,
  "sma50": 820.15,
  "last_close": 890.25,
  "signal": "BUY",
  "note": ""
}
```
