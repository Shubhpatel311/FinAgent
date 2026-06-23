"""
test_agent.py — Test Suite for FinAgent

Uses pytest with monkeypatch to mock tool responses so tests run without
real API calls. Validates:
1. Happy path: valid ticker produces a report with key_signals and confidence != "low"
2. Missing data: invalid ticker produces confidence == "low" and populated risk_flags
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.report_schema import FinancialReport


# ── Mock Data ────────────────────────────────────────────────────────────────

MOCK_MARKET_DATA_NVDA = {
    "ticker": "NVDA",
    "open": 950.25,
    "high": 980.50,
    "low": 945.00,
    "close": 975.80,
    "volume": 45_000_000,
    "pct_change": 12.35,
    "source": "yfinance",
}

MOCK_EARNINGS_NVDA = {
    "ticker": "NVDA",
    "quarter": "Q4",
    "revenue": 22_103_000_000,
    "net_income": 12_285_000_000,
    "eps": 4.93,
    "source": "SEC EDGAR",
}

MOCK_MARKET_DATA_ERROR = {
    "error": True,
    "message": "Both yfinance and Alpha Vantage returned no data for ticker 'XXXX999' (period=1mo).",
    "data": None,
}

MOCK_EARNINGS_ERROR = {
    "error": True,
    "message": "CIK not found for ticker 'XXXX999'.",
    "data": None,
}


# ── Helper: Build mock messages ─────────────────────────────────────────────

def _make_tool_message(name: str, content: dict) -> MagicMock:
    """Create a mock ToolMessage."""
    msg = MagicMock()
    msg.type = "tool"
    msg.name = name
    msg.content = json.dumps(content)
    return msg


def _make_ai_message(content: str) -> MagicMock:
    """Create a mock AIMessage."""
    msg = MagicMock()
    msg.type = "ai"
    msg.content = content
    return msg


# ── Test: Happy Path ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_happy_path(monkeypatch):
    """
    Test that a valid ticker (NVDA) produces a well-formed FinancialReport with:
    - Non-empty key_signals
    - confidence != "low"
    - Non-empty data_sources
    - raw_data_snapshot containing tool outputs
    """
    ai_response = json.dumps({
        "trend_summary": "NVDA shows strong upward momentum with 12.35% gains.",
        "key_signals": [
            "NVDA price up 12.35% over the period",
            "Revenue of $22.1B indicates strong growth",
            "EPS of $4.93 exceeds expectations",
        ],
        "risk_flags": [],
        "confidence": "high",
    })

    mock_messages = [
        _make_tool_message("get_market_data", MOCK_MARKET_DATA_NVDA),
        _make_tool_message("get_earnings_report", MOCK_EARNINGS_NVDA),
        _make_ai_message(ai_response),
    ]

    mock_result = {"messages": mock_messages}

    with patch("agent.orchestrator._create_agent_graph") as mock_create:
        mock_agent = MagicMock()
        mock_agent.ainvoke = AsyncMock(return_value=mock_result)
        mock_create.return_value = mock_agent

        from agent.orchestrator import run_agent

        report = await run_agent(
            query="Analyze NVDA performance",
            tickers=["NVDA"],
            date_range="1mo",
            report_type="trend",
        )

    # Assertions
    assert isinstance(report, FinancialReport)
    assert report.confidence != "low", f"Expected confidence != 'low', got '{report.confidence}'"
    assert len(report.key_signals) > 0, "Expected non-empty key_signals"
    assert len(report.data_sources) > 0, "Expected non-empty data_sources"
    assert "get_market_data" in report.raw_data_snapshot, "Expected market data in raw_data_snapshot"
    assert "get_earnings_report" in report.raw_data_snapshot, "Expected earnings data in raw_data_snapshot"
    assert report.tickers == ["NVDA"]
    assert report.query == "Analyze NVDA performance"


# ── Test: Missing Data ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_missing_data(monkeypatch):
    """
    Test that an invalid ticker (XXXX999) produces a FinancialReport with:
    - confidence == "low"
    - Non-empty risk_flags
    - raw_data_snapshot containing the error dicts
    """
    ai_response = json.dumps({
        "trend_summary": "Unable to perform analysis. Both market data and earnings data retrieval failed for ticker XXXX999.",
        "key_signals": [],
        "risk_flags": [
            "Market data unavailable for XXXX999",
            "Earnings data unavailable for XXXX999",
        ],
        "confidence": "low",
    })

    mock_messages = [
        _make_tool_message("get_market_data", MOCK_MARKET_DATA_ERROR),
        _make_tool_message("get_earnings_report", MOCK_EARNINGS_ERROR),
        _make_ai_message(ai_response),
    ]

    mock_result = {"messages": mock_messages}

    with patch("agent.orchestrator._create_agent_graph") as mock_create:
        mock_agent = MagicMock()
        mock_agent.ainvoke = AsyncMock(return_value=mock_result)
        mock_create.return_value = mock_agent

        from agent.orchestrator import run_agent

        report = await run_agent(
            query="Analyze XXXX999 performance",
            tickers=["XXXX999"],
            date_range="1mo",
            report_type="comparison",
        )

    # Assertions
    assert isinstance(report, FinancialReport)
    assert report.confidence == "low", f"Expected confidence 'low', got '{report.confidence}'"
    assert len(report.risk_flags) > 0, "Expected non-empty risk_flags when data is missing"
    assert report.tickers == ["XXXX999"]

    # Verify error dicts are preserved in raw_data_snapshot
    raw = report.raw_data_snapshot
    market_data = raw.get("get_market_data", {})
    assert market_data.get("error") is True, "Expected error flag in market data snapshot"


# ── Test: Report Schema Validation ──────────────────────────────────────────


def test_report_schema_defaults():
    """
    Test that FinancialReport can be constructed with minimal fields
    and that defaults are properly applied.
    """
    report = FinancialReport(query="test query", tickers=["TEST"])

    assert report.query == "test query"
    assert report.tickers == ["TEST"]
    assert report.confidence == "high"  # default
    assert report.data_sources == []
    assert report.key_signals == []
    assert report.risk_flags == []
    assert report.raw_data_snapshot == {}
    assert report.date_generated  # should be auto-populated


def test_report_schema_low_confidence():
    """
    Test that confidence can be set to 'low' and risk_flags populated.
    """
    report = FinancialReport(
        query="test",
        tickers=["FAIL"],
        confidence="low",
        risk_flags=["Data unavailable from market_data: API error"],
    )

    assert report.confidence == "low"
    assert len(report.risk_flags) == 1
    assert "Data unavailable" in report.risk_flags[0]


# ── Test: Retry Module ──────────────────────────────────────────────────────


def test_data_unavailable_error():
    """Test that DataUnavailableError formats correctly."""
    from agent.retry import DataUnavailableError

    err = DataUnavailableError(source="yfinance", detail="No data for XYZ")
    assert "yfinance" in str(err)
    assert "No data for XYZ" in str(err)
    assert err.source == "yfinance"
    assert err.detail == "No data for XYZ"


def test_prompt_adjuster_no_errors():
    """Test that prompt_adjuster returns empty string when no errors."""
    from agent.retry import prompt_adjuster

    context = {
        "get_market_data": {"ticker": "NVDA", "close": 100},
        "get_earnings_report": {"ticker": "NVDA", "revenue": 1000},
    }
    result = prompt_adjuster(context)
    assert result == ""


def test_prompt_adjuster_with_errors():
    """Test that prompt_adjuster generates a warning when tools have errors."""
    from agent.retry import prompt_adjuster

    context = {
        "get_market_data": {"error": True, "message": "API timeout", "data": None},
        "get_earnings_report": {"ticker": "NVDA", "revenue": 1000},
    }
    result = prompt_adjuster(context)
    assert "DATA GAP NOTICE" in result
    assert "get_market_data" in result
    assert "API timeout" in result
    assert "confidence" in result.lower()


# ── Test: Fund Balance Parser ────────────────────────────────────────────────


def test_amfi_nav_parser():
    """Test the AMFI NAV plain-text parser with sample data."""
    from agent.tools.fund_balance import _parse_amfi_nav

    sample_text = (
        "Scheme Code;ISIN Div Payout/ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date\n"
        "119551;INF846K01EW2;INF846K01EX0;Axis Bluechip Fund - Direct Plan - Growth Option;55.1234;11-Jun-2026\n"
        "120503;INF846K01DP1;-;Axis Long Term Equity Fund - Direct Plan - Growth;87.6543;11-Jun-2026\n"
    )

    result = _parse_amfi_nav(sample_text, "119551")
    assert result is not None
    assert result["fund_code"] == "119551"
    assert result["fund_name"] == "Axis Bluechip Fund - Direct Plan - Growth Option"
    assert result["nav"] == 55.1234
    assert result["source"] == "AMFI India"

    # Test not found
    result_missing = _parse_amfi_nav(sample_text, "999999")
    assert result_missing is None
