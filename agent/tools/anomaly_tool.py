"""
anomaly_tool.py — LangChain @tool wrapper for anomaly detection.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from agent.retry import DataUnavailableError


@tool
def detect_anomalies_tool(ticker: str, window_days: int = 90) -> dict[str, Any]:
    """Detect anomalous price/volume patterns using IsolationForest ML model.

    Analyzes normalized close price, volume z-score, and percentage change
    to find statistically unusual trading patterns.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA", "AAPL").
        window_days: Number of days to analyze (default: 90).
    """
    try:
        from agent.ml.anomaly import detect_anomalies
        return detect_anomalies(ticker, window_days)
    except Exception as e:
        raise DataUnavailableError(
            source="anomaly_detection",
            detail=f"Anomaly detection failed for '{ticker}': {e}",
        )
