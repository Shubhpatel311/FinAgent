"""
report_schema.py — Pydantic v2 Output Contract

Defines the FinancialReport model that serves as the structured output
schema for every agent response. This schema enforces type safety and
ensures all required fields (citations, raw data, confidence) are present.
"""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class FinancialReport(BaseModel):
    """
    Structured output schema for every agent analysis.

    This model serves a dual purpose:
    1. It is the API response contract for POST /analyze.
    2. It is the target schema for the LangChain StructuredOutputParser,
       ensuring the LLM's output is machine-parseable.

    Anti-hallucination fields:
    - raw_data_snapshot: stores the exact dict returned by every tool that was called.
    - data_sources: lists the 'source' field from every tool response for auditability.
    - confidence: automatically set to 'low' if any tool returned no data.
    """

    query: str = Field(
        ...,
        description="The original user query that initiated this analysis.",
    )

    tickers: list[str] = Field(
        default_factory=list,
        description="List of ticker symbols that were analyzed.",
    )

    date_generated: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO-8601 timestamp of when this report was generated.",
    )

    data_sources: list[str] = Field(
        default_factory=list,
        description=(
            "List of citation strings identifying every data source used. "
            "Populated from the 'source' field of each tool response."
        ),
    )

    trend_summary: str = Field(
        default="",
        description=(
            "A narrative summary of the analysis produced by the LLM, "
            "grounded entirely in the tool-retrieved data."
        ),
    )

    key_signals: list[str] = Field(
        default_factory=list,
        description=(
            "Bullet-point list of key insights and signals identified "
            "from the retrieved data."
        ),
    )

    risk_flags: list[str] = Field(
        default_factory=list,
        description=(
            "List of warnings, data gaps, and risk factors. "
            "Must include an entry for every tool that failed to return data."
        ),
    )

    raw_data_snapshot: dict = Field(
        default_factory=dict,
        description=(
            "Exact dictionary outputs returned by every tool that was called. "
            "This field exists for auditability — it proves the LLM's narrative "
            "is grounded in real data, not hallucinated."
        ),
    )

    # ── ML & Predictive Fields (Tier 3) ──────────────────────────────
    forecast: dict | None = Field(
        default=None,
        description="Price forecast data from the forecasting engine.",
    )

    anomaly_report: dict | None = Field(
        default=None,
        description="Anomaly detection results from IsolationForest.",
    )

    risk_metrics: dict | None = Field(
        default=None,
        description="Computed risk metrics (VaR, Sharpe, max drawdown, etc.).",
    )

    portfolio_weights: dict | None = Field(
        default=None,
        description="Optimized portfolio weights from mean-variance optimization.",
    )

    confidence: Literal["high", "medium", "low"] = Field(
        default="high",
        description=(
            "Overall confidence level of this report. "
            "Set to 'low' if any tool returned no data or raised an error. "
            "Set to 'medium' if data is partial. 'high' if all tools succeeded."
        ),
    )

    # ── Advanced Standout Features ──────────────────────────────────────────
    explanations: list[dict] = Field(
        default_factory=list,
        description="SHAP explainer outputs for stock verdicts.",
    )

    calibration: dict = Field(
        default_factory=dict,
        description="Confidence calibration result based on macro conditions.",
    )

    verdicts_overridden: bool = Field(
        default=False,
        description="Whether the AI's verdicts were overridden due to high macro risk.",
    )
