# sentiment-analyst

> **Reference only** — describes the original OpenClaw ephemeral subagent.
> In the local-Claude version this role is played by `agent-system/tools/sentiment_analyzer.py`.

## Role
Score recent news sentiment for each ticker using keyword analysis over
NewsAPI headlines from the past 7 days.

## Logic
1. Query NewsAPI for up to 10 articles per ticker (7-day lookback)
2. Score each headline against positive/negative keyword lists
3. Average scores; normalise to one decimal place
4. Return zero score with "Insufficient coverage" if < 3 articles found

## Output schema
```json
{
  "ticker": "NVDA",
  "score": 0.7,
  "top_theme": "beat revenue record gain",
  "n_headlines": 8
}
```

## Notes
- `score` is in range `[-1.0, +1.0]`
- Requires `NEWS_API_KEY` env variable; gracefully returns neutral score if absent
