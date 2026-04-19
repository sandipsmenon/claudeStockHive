"""
Retrieves P/E, market cap, sector, and earnings health for a single ticker via yfinance.
Mirrors the fundamental-analyst subagent / fundamental-snapshot skill from the OpenClaw design.
"""

import warnings
from typing import Dict, Optional

import yfinance as yf

warnings.filterwarnings("ignore", category=FutureWarning)


def analyze_ticker(ticker: str) -> Dict:
    try:
        info = yf.Ticker(ticker).info

        pe: Optional[float] = info.get("trailingPE") or info.get("forwardPE")
        market_cap: Optional[int] = info.get("marketCap")
        sector: str = info.get("sector") or "Unknown"
        industry: str = info.get("industry") or "Unknown"

        # Earnings health signals
        eps_actual: Optional[float] = info.get("epsActual") or info.get("epsTrailingTwelveMonths")
        eps_estimate: Optional[float] = info.get("epsEstimate")
        revenue_growth: Optional[float] = info.get("revenueGrowth")

        eps_beat_pct: Optional[float] = None
        if eps_actual is not None and eps_estimate and eps_estimate != 0:
            eps_beat_pct = (eps_actual - eps_estimate) / abs(eps_estimate)

        beat = eps_beat_pct is not None and eps_beat_pct > 0.05
        growing = revenue_growth is not None and revenue_growth > 0

        if beat and growing:
            earnings_health = "Strong"
            note = (
                f"EPS beat {eps_beat_pct * 100:.1f}%, "
                f"revenue +{revenue_growth * 100:.1f}% YoY"
            )
        elif beat or growing:
            earnings_health = "Mixed"
            note = "One positive earnings signal"
        else:
            earnings_health = "Weak"
            note = "Insufficient or negative earnings data"

        stretched = pe is not None and pe > 80

        return {
            "ticker": ticker,
            "pe_ratio": round(pe, 2) if pe is not None else None,
            "market_cap": market_cap,
            "sector": sector,
            "industry": industry,
            "earnings_health": earnings_health,
            "stretched": stretched,
            "note": note,
        }

    except Exception as exc:
        return {
            "ticker": ticker,
            "pe_ratio": None,
            "market_cap": None,
            "sector": "Unknown",
            "industry": "Unknown",
            "earnings_health": "Weak",
            "stretched": False,
            "note": f"Data unavailable: {exc}",
        }
