"""
Lightweight helpers to source live-ish market data for pricing inputs.

Uses yfinance for convenience; keep calls narrow and well-defined so they can be swapped
for internal feeds later.
"""

from __future__ import annotations

import os
from datetime import date

import httpx
import yfinance as yf
from dotenv import find_dotenv, load_dotenv

from .cache import cached

load_dotenv(find_dotenv())


class MarketDataError(RuntimeError):
    """Raised when live data could not be retrieved."""


def _pick_last_close(ticker: yf.Ticker, pricing_date: date | None) -> float:
    if pricing_date:
        # Pull a small window around the requested date to handle weekends/holidays.
        history = ticker.history(start=pricing_date, end=pricing_date, period="5d")
    else:
        history = ticker.history(period="5d")

    if history.empty:
        raise MarketDataError("No price data returned for requested window.")

    last_close = history["Close"].dropna()
    if last_close.empty:
        raise MarketDataError("No close prices available in returned data.")

    return float(last_close.iloc[-1])


@cached
def fetch_yahoo_spot(ticker: str, pricing_date: date | None = None) -> float:
    """
    Fetch last close for a ticker from Yahoo Finance.

    Args:
        ticker: e.g. "EURUSD=X" for EUR/USD FX rate or "AAPL" for Apple.
        pricing_date: Optional valuation date; if omitted, uses most recent close.

    Returns:
        Last available close price as float.
    """
    try:
        price = _pick_last_close(yf.Ticker(ticker), pricing_date)
    except Exception as exc:  # yfinance can raise many exception types
        raise MarketDataError(f"Failed to fetch price for {ticker}: {exc}") from exc
    return price


@cached
def fetch_fred_series_latest(
    series_id: str,
    api_key: str | None = None,
    observation_start: date | None = None,
    observation_end: date | None = None,
) -> float:
    """
    Fetch latest numeric observation for a FRED series.

    Args:
        series_id: e.g. "DGS10" (10y UST), "DTB3" (3M T-Bill).
        api_key: FRED API key; falls back to env var FRED_API_KEY if omitted.
        observation_start: Optional start date filter.
        observation_end: Optional end date filter.
    """
    key = api_key or os.getenv("FRED_API_KEY")
    if not key:
        raise MarketDataError(
            "FRED API key required; set FRED_API_KEY or pass api_key."
        )

    params: dict[str, str] = {
        "series_id": series_id,
        "api_key": key,
        "file_type": "json",
    }
    if observation_start:
        params["observation_start"] = observation_start.isoformat()
    if observation_end:
        params["observation_end"] = observation_end.isoformat()

    url = "https://api.stlouisfed.org/fred/series/observations"
    try:
        resp = httpx.get(url, params=params, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        raise MarketDataError(
            f"Failed to fetch FRED series {series_id}: {exc}"
        ) from exc

    observations = data.get("observations", [])
    for obs in reversed(list(observations)):
        value = obs.get("value")
        try:
            return float(value)
        except (TypeError, ValueError):
            continue

    raise MarketDataError(
        f"No numeric observations returned for FRED series {series_id}."
    )


@cached
def fetch_yahoo_history(ticker: str, period: str = "6mo") -> list[tuple[str, float]]:
    """
    Fetch historical closes for a ticker.

    Returns list of (date_iso, close) tuples.
    """
    try:
        df = yf.Ticker(ticker).history(period=period)
    except Exception as exc:
        raise MarketDataError(f"Failed to fetch history for {ticker}: {exc}") from exc
    if df.empty or "Close" not in df:
        raise MarketDataError(f"No history returned for {ticker}")
    df = df["Close"].dropna()
    return [(idx.strftime("%Y-%m-%d"), float(val)) for idx, val in df.items()]


__all__ = [
    "fetch_yahoo_spot",
    "fetch_fred_series_latest",
    "fetch_yahoo_history",
    "MarketDataError",
]
