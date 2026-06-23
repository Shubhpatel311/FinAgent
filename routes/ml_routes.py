"""
ml_routes.py — ML & Predictive Feature API Endpoints (Tier 3)

Sub-router for:
  POST /forecast
  POST /anomaly
  POST /portfolio/optimize
  GET  /risk-metrics/{ticker}
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ML & Predictive"])


# ── Request Models ───────────────────────────────────────────────────────────

class ForecastRequest(BaseModel):
    """Request body for POST /forecast."""
    ticker: str = Field(..., description="Stock ticker symbol", examples=["NVDA"])
    periods: int = Field(default=30, description="Number of days to forecast", ge=1, le=365)


class AnomalyRequest(BaseModel):
    """Request body for POST /anomaly."""
    ticker: str = Field(..., description="Stock ticker symbol", examples=["NVDA"])
    window_days: int = Field(default=90, description="Days to analyze", ge=10, le=365)


class PortfolioRequest(BaseModel):
    """Request body for POST /portfolio/optimize."""
    tickers: list[str] = Field(..., description="Tickers to include", min_length=2, examples=[["NVDA", "MSFT", "AAPL"]])
    method: Literal["max_sharpe", "min_volatility", "max_return"] = Field(
        default="max_sharpe",
        description="Optimization strategy",
    )


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/forecast", summary="Forecast stock prices")
async def forecast(request: ForecastRequest):
    """
    Generate price forecast using AutoARIMA time-series analysis.
    Returns predicted prices, confidence bounds, and trend direction.
    """
    try:
        from agent.ml.forecaster import forecast_price
        result = forecast_price(request.ticker, request.periods)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Forecast failed for %s", request.ticker)
        raise HTTPException(status_code=500, detail=f"Forecast failed: {e}")


@router.post("/anomaly", summary="Detect price anomalies")
async def anomaly(request: AnomalyRequest):
    """
    Detect anomalous price/volume patterns using IsolationForest ML model.
    Returns anomaly dates, scores, and severity assessment.
    """
    try:
        from agent.ml.anomaly import detect_anomalies
        result = detect_anomalies(request.ticker, request.window_days)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Anomaly detection failed for %s", request.ticker)
        raise HTTPException(status_code=500, detail=f"Anomaly detection failed: {e}")


@router.post("/portfolio/optimize", summary="Optimize portfolio allocation")
async def portfolio_optimize(request: PortfolioRequest):
    """
    Optimize portfolio weights using mean-variance optimization.
    Returns optimal weights, expected return, volatility, and Sharpe ratio.
    """
    try:
        from agent.ml.portfolio import optimize_portfolio
        result = optimize_portfolio(request.tickers, request.method)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Portfolio optimization failed")
        raise HTTPException(status_code=500, detail=f"Portfolio optimization failed: {e}")


@router.get("/risk-metrics/{ticker}", summary="Compute risk metrics")
async def risk_metrics(ticker: str, period_days: int = 252):
    """
    Compute risk metrics for a stock ticker.
    Returns annualized return, volatility, Sharpe ratio, VaR, and max drawdown.
    """
    try:
        from agent.ml.risk_metrics import compute_risk_metrics
        result = compute_risk_metrics(ticker, period_days)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Risk metrics failed for %s", ticker)
        raise HTTPException(status_code=500, detail=f"Risk metrics computation failed: {e}")
