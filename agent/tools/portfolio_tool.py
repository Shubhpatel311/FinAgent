"""
portfolio_tool.py — LangChain @tool wrapper for portfolio optimization.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from agent.retry import DataUnavailableError


@tool
def optimize_portfolio_tool(
    tickers: list[str],
    method: str = "max_sharpe",
) -> dict[str, Any]:
    """Optimize portfolio allocation using mean-variance optimization.

    Uses PyPortfolioOpt EfficientFrontier to find optimal asset weights.
    Supports max_sharpe, min_volatility, and max_return strategies.

    Args:
        tickers: List of stock ticker symbols to include in the portfolio.
        method: Optimization method — "max_sharpe", "min_volatility", or "max_return".
    """
    try:
        from agent.ml.portfolio import optimize_portfolio
        return optimize_portfolio(tickers, method)
    except Exception as e:
        raise DataUnavailableError(
            source="portfolio_optimization",
            detail=f"Portfolio optimization failed: {e}",
        )
