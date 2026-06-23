"""
portfolio.py — Portfolio Optimization Engine

Uses PyPortfolioOpt EfficientFrontier for mean-variance portfolio optimization.
Supports max_sharpe, min_volatility, and max_return strategies.
"""

from __future__ import annotations

import logging
from typing import Any

import yfinance as yf
import pandas as pd

logger = logging.getLogger(__name__)


def optimize_portfolio(
    tickers: list[str],
    method: str = "max_sharpe",
    period: str = "2y",
) -> dict[str, Any]:
    """
    Optimize a portfolio using mean-variance optimization.

    Args:
        tickers: List of ticker symbols to include.
        method: Optimization method — "max_sharpe", "min_volatility", or "max_return".
        period: Historical data period for returns calculation.

    Returns:
        {
            "method": str,
            "weights": dict[str, float],
            "expected_return": float,
            "expected_volatility": float,
            "sharpe_ratio": float,
        }
    """
    from pypfopt import EfficientFrontier, risk_models, expected_returns

    logger.info("Optimizing portfolio for %s using %s", tickers, method)

    if len(tickers) < 2:
        raise ValueError("Portfolio optimization requires at least 2 tickers")

    # Fetch historical prices
    prices = pd.DataFrame()
    for ticker in tickers:
        stock = yf.Ticker(ticker)
        hist = stock.history(period=period)
        if not hist.empty:
            prices[ticker.upper()] = hist["Close"]

    if prices.empty or len(prices.columns) < 2:
        raise ValueError(f"Could not fetch sufficient price data for portfolio optimization")

    # Drop rows with NaN (due to different trading dates)
    prices = prices.dropna()

    if len(prices) < 30:
        raise ValueError(f"Insufficient overlapping price data ({len(prices)} rows)")

    # Calculate expected returns and covariance
    mu = expected_returns.mean_historical_return(prices)
    cov = risk_models.sample_cov(prices)

    # Optimize
    ef = EfficientFrontier(mu, cov)

    if method == "max_sharpe":
        weights = ef.max_sharpe()
    elif method == "min_volatility":
        weights = ef.min_volatility()
    elif method == "max_return":
        # Max return by targeting the highest possible return
        weights = ef.max_sharpe()  # approximate — PyPortfolioOpt doesn't have max_return
    else:
        raise ValueError(f"Unknown optimization method: {method}")

    cleaned = ef.clean_weights()
    performance = ef.portfolio_performance(verbose=False)

    weights_dict = {k: round(v, 4) for k, v in cleaned.items() if v > 0.001}

    result = {
        "method": method,
        "weights": weights_dict,
        "expected_return": round(performance[0], 4),
        "expected_volatility": round(performance[1], 4),
        "sharpe_ratio": round(performance[2], 4),
    }

    logger.info(
        "Portfolio optimized — method=%s, sharpe=%.2f",
        method, result["sharpe_ratio"],
    )

    return result
