"""
risk_metrics.py — Financial Risk Metrics Calculator

Computes standard risk metrics for a given ticker:
annualized return, annualized volatility, Sharpe ratio,
Value at Risk (VaR), and Maximum Drawdown.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import yfinance as yf

logger = logging.getLogger(__name__)


def compute_risk_metrics(ticker: str, period_days: int = 252) -> dict[str, Any]:
    """
    Compute risk metrics for a stock ticker.

    Args:
        ticker: Stock ticker symbol.
        period_days: Number of trading days to analyze (default: 252 = 1 year).

    Returns:
        {
            "ticker": str,
            "annualized_return": float,
            "annualized_volatility": float,
            "sharpe_ratio": float,
            "var_95": float,
            "var_99": float,
            "max_drawdown": float,
        }
    """
    logger.info("Computing risk metrics for %s over %d days", ticker, period_days)

    # Map trading days to yfinance period
    if period_days <= 30:
        period = "1mo"
    elif period_days <= 90:
        period = "3mo"
    elif period_days <= 180:
        period = "6mo"
    elif period_days <= 252:
        period = "1y"
    else:
        period = "2y"

    stock = yf.Ticker(ticker)
    df = stock.history(period=period)

    if df.empty or len(df) < 10:
        raise ValueError(f"Insufficient data for {ticker} (got {len(df)} rows)")

    close = df["Close"].values.astype(float)

    # Daily returns
    daily_returns = np.diff(close) / close[:-1]

    # Annualized return
    mean_daily = np.mean(daily_returns)
    annualized_return = mean_daily * 252

    # Annualized volatility
    daily_std = np.std(daily_returns, ddof=1)
    annualized_vol = daily_std * np.sqrt(252)

    # Sharpe ratio (assuming risk-free rate of 4.5%)
    risk_free_rate = 0.045
    sharpe = (annualized_return - risk_free_rate) / annualized_vol if annualized_vol > 0 else 0.0

    # Value at Risk (historical)
    var_95 = float(np.percentile(daily_returns, 5))
    var_99 = float(np.percentile(daily_returns, 1))

    # Maximum Drawdown
    cumulative = np.cumprod(1 + daily_returns)
    running_max = np.maximum.accumulate(cumulative)
    drawdowns = (cumulative - running_max) / running_max
    max_drawdown = float(np.min(drawdowns))

    result = {
        "ticker": ticker.upper(),
        "annualized_return": round(annualized_return, 4),
        "annualized_volatility": round(annualized_vol, 4),
        "sharpe_ratio": round(sharpe, 4),
        "var_95": round(var_95, 4),
        "var_99": round(var_99, 4),
        "max_drawdown": round(max_drawdown, 4),
    }

    logger.info("Risk metrics for %s — sharpe=%.2f, maxDD=%.2f%%",
                ticker, sharpe, max_drawdown * 100)

    return result
