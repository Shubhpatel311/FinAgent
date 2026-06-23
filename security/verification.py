"""
verification.py — LLM Output Verification

Applies regex-based verification to the LLM's final response to ensure
it contains required elements, such as citations or source lists.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from agent.report_schema import FinancialReport

logger = logging.getLogger(__name__)


def apply_verification(state: dict[str, Any]) -> dict[str, Any]:
    """
    LangGraph node that verifies the final report content.
    Currently checks if the trend_summary contains brackets indicating
    citations (e.g., [1] or [Source]) if data_sources are present.

    Returns the unmodified state if verification passes.
    If it fails, it appends a warning to the trend_summary.
    """
    report_data = state.get("report", {})
    
    # If using Pydantic object
    if hasattr(report_data, "trend_summary"):
        summary = report_data.trend_summary
        sources = report_data.data_sources
        is_dict = False
    else:
        summary = report_data.get("trend_summary", "")
        sources = report_data.get("data_sources", [])
        is_dict = True

    if not summary or not sources:
        return state

    # Look for any bracketed text like [1], [yfinance], [SEC]
    citation_pattern = re.compile(r"\[.*?\]")
    has_citations = bool(citation_pattern.search(summary))

    if not has_citations:
        logger.warning("Verification failed: Report summary lacks citations.")
        warning_msg = "\n\n(Warning: The agent did not provide inline citations for this summary.)"
        
        if is_dict:
            report_data["trend_summary"] += warning_msg
        else:
            report_data.trend_summary += warning_msg

    return state
