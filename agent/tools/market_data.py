"""
market_data.py — Market Data Retrieval Tool

LangChain @tool that fetches OHLCV + percentage change for a given ticker.
Primary source: yfinance (free, no API key).
Fallback source: Alpha Vantage (requires ALPHA_VANTAGE_KEY).

Returns a strictly typed dict with keys:
    ticker, open, high, low, close, volume, pct_change, source
"""

from __future__ import annotations

import logging
from typing import Any

import requests
import yfinance as yf
from langchain_core.tools import tool

from agent.retry import DataUnavailableError, fetch_with_retry
from config import get_settings

try:
    from cache.redis_cache import cache_tool
except ImportError:
    def cache_tool(*a, **kw):
        def _d(f): return f
        return _d

logger = logging.getLogger(__name__)


def _fetch_yfinance(ticker: str, period: str) -> dict[str, Any] | None:
    """
    Attempt to fetch OHLCV data from yfinance.

    Returns a formatted dict on success, or None if the DataFrame is empty.
    """
    logger.info("Fetching market data for %s (period=%s) from yfinance", ticker, period)
    stock = yf.Ticker(ticker)
    df = stock.history(period=period)

    if df.empty:
        logger.warning("yfinance returned empty DataFrame for %s", ticker)
        return None

    latest = df.iloc[-1]
    first_close = df.iloc[0]["Close"]
    last_close = latest["Close"]
    pct_change = round(((last_close - first_close) / first_close) * 100, 4) if first_close else 0.0

    return {
        "ticker": ticker.upper(),
        "open": round(float(latest["Open"]), 4),
        "high": round(float(latest["High"]), 4),
        "low": round(float(latest["Low"]), 4),
        "close": round(float(last_close), 4),
        "volume": int(latest["Volume"]),
        "pct_change": pct_change,
        "source": "yfinance",
    }


def _fetch_alpha_vantage(ticker: str) -> dict[str, Any] | None:
    """
    Fallback: fetch the most recent daily OHLCV from Alpha Vantage.

    Returns a formatted dict on success, or None on failure.
    """
    settings = get_settings()
    logger.info("Falling back to Alpha Vantage for %s", ticker)

    url = "https://www.alphavantage.co/query"
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": ticker,
        "apikey": settings.ALPHA_VANTAGE_KEY,
        "outputsize": "compact",
    }

    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    ts = data.get("Time Series (Daily)")
    if not ts:
        logger.warning("Alpha Vantage returned no time series for %s", ticker)
        return None

    # Get the two most recent dates for pct_change calculation
    sorted_dates = sorted(ts.keys(), reverse=True)
    latest_date = sorted_dates[0]
    latest = ts[latest_date]

    pct_change = 0.0
    if len(sorted_dates) >= 2:
        prev_date = sorted_dates[1]
        prev_close = float(ts[prev_date]["4. close"])
        curr_close = float(latest["4. close"])
        if prev_close:
            pct_change = round(((curr_close - prev_close) / prev_close) * 100, 4)

    return {
        "ticker": ticker.upper(),
        "open": round(float(latest["1. open"]), 4),
        "high": round(float(latest["2. high"]), 4),
        "low": round(float(latest["3. low"]), 4),
        "close": round(float(latest["4. close"]), 4),
        "volume": int(latest["5. volume"]),
        "pct_change": pct_change,
        "source": "Alpha Vantage",
    }


@cache_tool("market", ttl=300)
def _fetch_market_data_impl(ticker: str, period: str) -> dict[str, Any]:
    """
    Internal implementation: try yfinance first, then Alpha Vantage.
    Raises DataUnavailableError if both sources fail.
    """
    # Primary source
    result = _fetch_yfinance(ticker, period)
    if result is not None:
        return result

    # Fallback source
    try:
        result = _fetch_alpha_vantage(ticker)
        if result is not None:
            return result
    except Exception as exc:
        logger.error("Alpha Vantage also failed for %s: %s", ticker, exc)

    raise DataUnavailableError(
        source="market_data",
        detail=f"Both yfinance and Alpha Vantage returned no data for ticker '{ticker}' (period={period}).",
    )


@tool
def get_market_data(ticker: str, period: str = "1mo") -> dict[str, Any]:
    """Fetch OHLCV market data and percentage change for a stock ticker.

    Uses yfinance as primary source with Alpha Vantage as fallback.
    Returns a dict with keys: ticker, open, high, low, close, volume, pct_change, source.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA", "MSFT", "AAPL").
        period: Time period for historical data (e.g., "1d", "5d", "1mo", "3mo", "1y").
    """
    return fetch_with_retry(_fetch_market_data_impl, ticker, period)
