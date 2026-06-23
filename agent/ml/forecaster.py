"""
forecaster.py — Time-Series Price Forecasting

Uses statsforecast AutoARIMA (pure Python, no cmdstan required) to forecast
stock prices based on 2 years of daily close data from yfinance.

Returns a standardized dict with predicted prices, confidence bounds,
and trend direction.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import yfinance as yf

logger = logging.getLogger(__name__)


def forecast_price(ticker: str, periods: int = 30) -> dict[str, Any]:
    """
    Forecast future stock prices using AutoARIMA.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA").
        periods: Number of days to forecast (default: 30).

    Returns:
        {
            "ticker": str,
            "forecast_days": int,
            "predicted_prices": list[float],
            "lower_bound": list[float],
            "upper_bound": list[float],
            "dates": list[str],
            "trend_direction": "up" | "down" | "flat",
        }
    """
    from statsforecast import StatsForecast
    from statsforecast.models import AutoARIMA
    import pandas as pd

    logger.info("Forecasting %s for %d days using AutoARIMA", ticker, periods)

    # Fetch 2 years of daily data
    stock = yf.Ticker(ticker)
    df = stock.history(period="2y")

    if df.empty or len(df) < 30:
        raise ValueError(f"Insufficient historical data for {ticker} (got {len(df)} rows, need 30+)")

    # Prepare data for statsforecast (requires columns: unique_id, ds, y)
    sf_df = pd.DataFrame({
        "unique_id": ticker.upper(),
        "ds": df.index.tz_localize(None),
        "y": df["Close"].values.astype(float),
    })

    # Fit and forecast
    model = StatsForecast(
        models=[AutoARIMA(season_length=5)],  # 5 trading days per week
        freq="B",  # business days
    )
    model.fit(sf_df)
    forecast = model.predict(h=periods, level=[95])

    # Extract results
    predicted = forecast["AutoARIMA"].values.tolist()
    lower = forecast.get("AutoARIMA-lo-95", forecast["AutoARIMA"]).values.tolist()
    upper = forecast.get("AutoARIMA-hi-95", forecast["AutoARIMA"]).values.tolist()
    dates = forecast["ds"].dt.strftime("%Y-%m-%d").tolist()

    # Determine trend direction (±2% threshold)
    last_close = float(df["Close"].iloc[-1])
    last_forecast = predicted[-1] if predicted else last_close
    pct_change = ((last_forecast - last_close) / last_close) * 100

    if pct_change > 2:
        trend = "up"
    elif pct_change < -2:
        trend = "down"
    else:
        trend = "flat"

    # Round all values
    predicted = [round(p, 4) for p in predicted]
    lower = [round(l, 4) for l in lower]
    upper = [round(u, 4) for u in upper]

    logger.info("Forecast complete for %s — trend: %s", ticker, trend)

    return {
        "ticker": ticker.upper(),
        "forecast_days": periods,
        "predicted_prices": predicted,
        "lower_bound": lower,
        "upper_bound": upper,
        "dates": dates,
        "trend_direction": trend,
    }
