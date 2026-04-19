"""
Fetches Nasdaq-100 price data via yfinance and returns the top-10 four-week gainers.
Mirrors the data-fetcher subagent / stock-data-fetcher skill from the OpenClaw design.
"""

import json
import os
import warnings
from pathlib import Path
from typing import List, Dict

import yfinance as yf
import pandas as pd

warnings.filterwarnings("ignore", category=FutureWarning)

TICKERS_PATH = Path(__file__).parents[1] / "config" / "nasdaq100-tickers.json"
MIN_TRADING_DAYS = 18  # require at least 18 of the 20 lookback days


def _load_tickers() -> List[str]:
    with open(TICKERS_PATH) as f:
        return json.load(f)["tickers"]


def get_top10_gainers() -> List[Dict]:
    """
    Downloads 60 days of daily closes for all Nasdaq-100 tickers in one batch,
    computes the trailing 20-trading-day return for each, and returns the top 10.
    """
    tickers = _load_tickers()

    # Batch download — far more efficient than one request per ticker
    raw = yf.download(
        tickers,
        period="60d",
        interval="1d",
        auto_adjust=True,
        progress=False,
        threads=True,
    )

    # yfinance returns a MultiIndex when multiple tickers are requested
    if isinstance(raw.columns, pd.MultiIndex):
        closes = raw["Close"]
    else:
        closes = raw[["Close"]]
        closes.columns = tickers[:1]

    results: List[Dict] = []
    for ticker in tickers:
        if ticker not in closes.columns:
            continue
        series = closes[ticker].dropna()
        if len(series) < MIN_TRADING_DAYS:
            continue
        last_close = float(series.iloc[-1])
        close_20_ago = float(series.iloc[-20])
        if close_20_ago == 0:
            continue
        return_4w = (last_close / close_20_ago) - 1
        results.append(
            {
                "ticker": ticker,
                "return_4w_pct": round(return_4w * 100, 2),
                "last_close": round(last_close, 2),
            }
        )

    results.sort(key=lambda x: x["return_4w_pct"], reverse=True)
    return results[:10]
