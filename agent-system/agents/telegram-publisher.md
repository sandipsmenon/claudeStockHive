# telegram-publisher

> **Reference only** — describes the original OpenClaw ephemeral subagent.
> In the local-Claude version this role is played by `agent-system/tools/publisher.py`.

## Role
Format the orchestrator's decision payload as a human-readable report and
deliver it to the configured output channels.

## Output channels (priority order)
1. **Console** — always printed
2. **Log file** — always written to `agent-system/logs/report_<timestamp>.txt`
3. **Telegram** — sent when `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are set

## Telegram constraints
- Messages are truncated to 4 000 characters (Telegram limit)
- Markdown V2 formatting with monospace code block

## Report sections
1. Header — date, market view, breadth stats
2. Claude AI narrative (3-4 sentences)
3. Top-5 buy candidates with composite score, RSI, P/E, sector, earnings, sentiment
4. Excluded tickers with reasons
5. Full top-10 gainers table with 4-week return %
