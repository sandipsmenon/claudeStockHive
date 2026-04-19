"""
Computes RSI(14), MACD(12,26,9), SMA20, SMA50 for a single ticker via yfinance + pandas-ta.
Mirrors the technical-analyst subagent / technical-indicators skill from the OpenClaw design.
"""

import warnings
from typing import Dict

import yfinance as yf
import pandas_ta as ta

warnings.filterwarnings("ignore", category=FutureWarning)


def analyze_ticker(ticker: str) -> Dict:
    try:
        hist = yf.Ticker(ticker).history(period="90d", auto_adjust=True)
        if hist.empty or len(hist) < 50:
            return _empty(ticker, "Insufficient price history")

        close = hist["Close"].dropna()

        rsi_series = ta.rsi(close, length=14)
        macd_df = ta.macd(close, fast=12, slow=26, signal=9)
        sma20_series = ta.sma(close, length=20)
        sma50_series = ta.sma(close, length=50)

        if rsi_series is None or macd_df is None:
            return _empty(ticker, "Indicator computation failed")

        rsi = float(rsi_series.iloc[-1])
        macd_hist = float(macd_df["MACDh_12_26_9"].iloc[-1])
        sma20 = float(sma20_series.iloc[-1])
        sma50 = float(sma50_series.iloc[-1])
        last_close = float(close.iloc[-1])

        # Signal logic per the original skill specification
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
            "ticker": ticker,
            "rsi": round(rsi, 2),
            "macd_hist": round(macd_hist, 4),
            "sma20": round(sma20, 2),
            "sma50": round(sma50, 2),
            "last_close": round(last_close, 2),
            "signal": signal,
            "note": note,
        }

    except Exception as exc:
        return _empty(ticker, str(exc))


def _empty(ticker: str, reason: str) -> Dict:
    return {
        "ticker": ticker,
        "rsi": 50.0,
        "macd_hist": 0.0,
        "sma20": 0.0,
        "sma50": 0.0,
        "last_close": 0.0,
        "signal": "HOLD",
        "note": f"Data unavailable: {reason}",
    }
