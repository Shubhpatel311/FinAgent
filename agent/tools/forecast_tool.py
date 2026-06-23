"""
forecast_tool.py — LangChain @tool wrapper for price forecasting.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from agent.retry import DataUnavailableError


@tool
def forecast_price_tool(ticker: str, periods: int = 30) -> dict[str, Any]:
    """Forecast future stock prices using AutoARIMA time-series analysis.

    Retrieves 2 years of daily close prices and generates a forecast for the
    specified number of future trading days with confidence bounds.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA", "AAPL").
        periods: Number of trading days to forecast (default: 30).
    """
    try:
        from agent.ml.forecaster import forecast_price
        return forecast_price(ticker, periods)
    except Exception as e:
        raise DataUnavailableError(
            source="forecast",
            detail=f"Price forecasting failed for '{ticker}': {e}",
        )
