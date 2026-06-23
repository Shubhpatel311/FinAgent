"""
anomaly.py — Anomaly Detection Engine

Uses scikit-learn IsolationForest to detect anomalous price/volume patterns
in stock data. Analyzes normalized close price, volume z-score, and
percentage change as features.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import yfinance as yf

logger = logging.getLogger(__name__)


def detect_anomalies(ticker: str, window_days: int = 90) -> dict[str, Any]:
    """
    Detect anomalies in stock price/volume data using IsolationForest.

    Args:
        ticker: Stock ticker symbol.
        window_days: Number of days to analyze (default: 90).

    Returns:
        {
            "ticker": str,
            "anomalies_detected": int,
            "anomaly_dates": list[str],
            "anomaly_scores": list[float],
            "latest_is_anomaly": bool,
            "severity": "none" | "low" | "high",
        }
    """
    from sklearn.ensemble import IsolationForest

    logger.info("Detecting anomalies for %s over %d days", ticker, window_days)

    # Fetch data
    period = f"{window_days}d"
    stock = yf.Ticker(ticker)
    df = stock.history(period=period)

    if df.empty or len(df) < 10:
        raise ValueError(f"Insufficient data for {ticker} (got {len(df)} rows, need 10+)")

    # Feature engineering
    close = df["Close"].values.astype(float)
    volume = df["Volume"].values.astype(float)

    # Normalized close price (0-1 scaling)
    close_min, close_max = close.min(), close.max()
    close_norm = (close - close_min) / (close_max - close_min + 1e-8)

    # Volume z-score
    vol_mean, vol_std = volume.mean(), volume.std()
    volume_zscore = (volume - vol_mean) / (vol_std + 1e-8)

    # Percentage change
    pct_change = np.zeros_like(close)
    pct_change[1:] = np.diff(close) / close[:-1] * 100

    # Build feature matrix
    X = np.column_stack([close_norm, volume_zscore, pct_change])

    # Fit IsolationForest
    model = IsolationForest(
        contamination=0.05,
        random_state=42,
        n_estimators=100,
    )
    predictions = model.fit_predict(X)
    scores = model.decision_function(X)

    # Extract anomalies (predicted as -1)
    anomaly_mask = predictions == -1
    anomaly_indices = np.where(anomaly_mask)[0]
    anomaly_dates = df.index[anomaly_mask].strftime("%Y-%m-%d").tolist()
    anomaly_scores_list = scores[anomaly_mask].tolist()

    # Determine severity
    num_anomalies = len(anomaly_dates)
    if num_anomalies == 0:
        severity = "none"
    elif num_anomalies <= 3:
        severity = "low"
    else:
        severity = "high"

    # Check if the latest data point is anomalous
    latest_is_anomaly = bool(anomaly_mask[-1]) if len(anomaly_mask) > 0 else False

    logger.info(
        "Anomaly detection complete for %s — %d anomalies, severity=%s",
        ticker, num_anomalies, severity,
    )

    return {
        "ticker": ticker.upper(),
        "anomalies_detected": num_anomalies,
        "anomaly_dates": anomaly_dates,
        "anomaly_scores": [round(s, 4) for s in anomaly_scores_list],
        "latest_is_anomaly": latest_is_anomaly,
        "severity": severity,
    }
