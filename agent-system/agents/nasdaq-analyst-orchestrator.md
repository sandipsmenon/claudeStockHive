# nasdaq-analyst-orchestrator

> **Reference only** — describes the original OpenClaw orchestrator agent.
> In the local-Claude version this role is played by `agent-system/orchestrator.py`.

## Role
Persistent agent that coordinates the full Nasdaq-100 analysis pipeline and
publishes the final top-5 buy recommendations.

## Execution stages
1. **Rank** — call data-fetcher to identify top-10 four-week gainers
2. **Analyse (parallel)** — fan out to technical-analyst, fundamental-analyst,
   sentiment-analyst simultaneously
3. **Aggregate** — collect all three analysis payloads
4. **Decide** — pass aggregated data to `scripts/decision_engine.py`
5. **Filter** — apply hard exclusions (RSI > 70, P/E > 80)
6. **Publish** — send top-5 report via telegram-publisher

## Scoring weights
| Dimension   | Weight |
|-------------|--------|
| Technical   | 40 %   |
| Fundamental | 30 %   |
| Sentiment   | 30 %   |

## Market-view thresholds
- **BULLISH** — BUY signals ≥ 6, avg sentiment ≥ 0.1, avg RSI < 70
- **BEARISH** — BUY signals ≤ 3 *or* avg sentiment ≤ −0.1
- **NEUTRAL** — everything else

## Timeout / retry
- 20-minute hard timeout per run
- Single automatic retry on failure
