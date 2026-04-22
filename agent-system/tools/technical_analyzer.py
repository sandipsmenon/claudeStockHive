"""
Computes RSI(14), MACD(12,26,9), SMA20, SMA50 for a single ticker.

Data source priority:
  1. Alpha Vantage TIME_SERIES_DAILY_ADJUSTED  (when ALPHA_VANTAGE_API_KEY is set)
  2. yfinance                                  (fallback if key missing or API fails)

Indicators are computed with pure pandas — no pandas-ta or ta-lib required.
Free-tier Alpha Vantage allows 25 req/day — 1 call per ticker per run.
"""

import os
import warnings
from typing import Dict, Tuple

import pandas as pd
import requests

warnings.filterwarnings("ignore", category=FutureWarning)

_AV_BASE = "https://www.alphavantage.co/query"
_AV_KEY = os.environ.get("ALPHA_VANTAGE_API_KEY", "")


# ─── Indicator helpers (pure pandas, no extra dependency) ────────────────────

def _rsi(close: pd.Series, period: int = 14) -> float:
    """Wilder's RSI."""
    delta = close.diff()
    gain  = delta.clip(lower=0)
    loss  = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1])


def _macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[float, float, float]:
    """Returns (macd_line, signal_line, histogram) — last value of each."""
    ema_fast   = close.ewm(span=fast, adjust=False).mean()
    ema_slow   = close.ewm(span=slow, adjust=False).mean()
    macd_line  = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram   = macd_line - signal_line
    return float(macd_line.iloc[-1]), float(signal_line.iloc[-1]), float(histogram.iloc[-1])


def _sma(close: pd.Series, period: int) -> float:
    return float(close.rolling(window=period).mean().iloc[-1])


# ─── Data fetchers ────────────────────────────────────────────────────────────

def _fetch_alpha_vantage(ticker: str) -> pd.Series:
    """
    Fetches daily close prices via the free TIME_SERIES_DAILY endpoint.
    Returns a Series indexed by pd.Timestamp, sorted ascending (oldest → newest).
    Raises ValueError on rate-limit, bad key, or unknown symbol.

    Endpoint used: TIME_SERIES_DAILY  (free tier)
    Note: TIME_SERIES_DAILY_ADJUSTED is a premium-only endpoint.
    """
    params = {
        "function": "TIME_SERIES_DAILY",   # free-tier endpoint
        "symbol": ticker,
        "outputsize": "compact",           # last 100 trading days
        "datatype": "json",
        "apikey": _AV_KEY,
    }
    url = f"{_AV_BASE}?function=TIME_SERIES_DAILY&symbol={ticker}&outputsize=compact"
    print(f"\n  [Alpha Vantage] Endpoint : GET {url}&apikey=***")

    resp = requests.get(_AV_BASE, params=params, timeout=20)
    resp.raise_for_status()
    data = resp.json()

    ts = data.get("Time Series (Daily)")
    if not ts:
        msg = data.get("Note") or data.get("Information") or str(data)
        raise ValueError(msg[:200])

    series = pd.Series(
        {pd.Timestamp(date): float(vals["4. close"]) for date, vals in ts.items()}
    ).sort_index()

    # ── Print raw data summary ────────────────────────────────────────────────
    print(f"  [Alpha Vantage] Received : {len(series)} daily closes for {ticker}")
    print(f"  [Alpha Vantage] Date range: {series.index[0].date()} → {series.index[-1].date()}")
    print(f"  [Alpha Vantage] Close prices (last 5 trading days):")
    for date, close in series.iloc[-5:].items():
        print(f"                    {date.date()}  ${close:.2f}")

    return series


def _fetch_yfinance(ticker: str) -> pd.Series:
    """Fallback price fetcher using yfinance."""
    import yfinance as yf
    print(f"\n  [yfinance] Fetching 90-day daily OHLCV for {ticker} ...")
    hist = yf.Ticker(ticker).history(period="90d", auto_adjust=True)
    if hist.empty:
        raise ValueError("yfinance returned empty data")
    series = hist["Close"].dropna().sort_index()

    # ── Print raw data summary ────────────────────────────────────────────────
    print(f"  [yfinance] Received : {len(series)} daily closes for {ticker}")
    print(f"  [yfinance] Date range: {series.index[0].date()} → {series.index[-1].date()}")
    print(f"  [yfinance] Close prices (last 5 trading days):")
    for date, close in series.iloc[-5:].items():
        print(f"               {date.date()}  ${close:.2f}")

    return series


# ─── Public API ───────────────────────────────────────────────────────────────

def analyze_ticker(ticker: str) -> Dict:
    """
    Returns a dict with RSI, MACD histogram, SMA20, SMA50, last close, and a
    BUY / SELL / HOLD signal derived from those indicators.
    """
    try:
        # Prefer Alpha Vantage; fall back to yfinance
        source = "alpha_vantage"
        if _AV_KEY:
            try:
                close = _fetch_alpha_vantage(ticker)
            except Exception as av_err:
                # Surface the AV error as a warning and fall back
                print(f"  WARN [{ticker}] Alpha Vantage error ({av_err}); falling back to yfinance")
                close = _fetch_yfinance(ticker)
                source = "yfinance_fallback"
        else:
            close = _fetch_yfinance(ticker)
            source = "yfinance"

        if len(close) < 50:
            return _empty(ticker, "Insufficient price history", source)

        rsi             = _rsi(close)
        _, _, macd_hist = _macd(close)
        sma20           = _sma(close, 20)
        sma50           = _sma(close, 50)
        last_close      = float(close.iloc[-1])

        # ── Signal logic ──────────────────────────────────────────────────────
        note = ""
        if rsi > 70:
            signal = "HOLD"
            note = "Overbought (RSI > 70)"
        elif last_close > sma50 and macd_hist > 0 and rsi >= 40:
            signal = "BUY"
        elif last_close < sma50 and macd_hist < 0:
            signal = "SELL"
        else:
            signal = "HOLD"

        return {
            "ticker":     ticker,
            "rsi":        round(rsi, 2),
            "macd_hist":  round(macd_hist, 4),
            "sma20":      round(sma20, 2),
            "sma50":      round(sma50, 2),
            "last_close": round(last_close, 2),
            "signal":     signal,
            "note":       note,
            "source":     source,
        }

    except Exception as exc:
        return _empty(ticker, str(exc), "error")


def _empty(ticker: str, reason: str, source: str = "error") -> Dict:
    return {
        "ticker":     ticker,
        "rsi":        50.0,
        "macd_hist":  0.0,
        "sma20":      0.0,
        "sma50":      0.0,
        "last_close": 0.0,
        "signal":     "HOLD",
        "note":       f"Data unavailable: {reason}",
        "source":     source,
    }
