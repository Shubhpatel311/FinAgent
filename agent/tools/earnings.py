"""
earnings.py — SEC EDGAR Earnings Retrieval Tool

LangChain @tool that fetches quarterly earnings data (revenue, net income, EPS)
from the SEC EDGAR XBRL CompanyFacts API.

Workflow:
1. Map ticker → CIK via SEC's company_tickers.json.
2. Fetch XBRL company facts for that CIK.
3. Extract the requested quarter's revenue, net income, and EPS.
4. Return a strictly typed dict with source citation.
"""

from __future__ import annotations

import logging
from typing import Any

import requests
from langchain_core.tools import tool

from agent.retry import DataUnavailableError, fetch_with_retry

try:
    from cache.redis_cache import cache_tool
except ImportError:
    def cache_tool(*a, **kw):
        def _d(f): return f
        return _d

logger = logging.getLogger(__name__)

# SEC EDGAR requires a User-Agent header identifying the requester
SEC_HEADERS = {
    "User-Agent": "FinAgent/1.0 (finagent@example.com)",
    "Accept": "application/json",
}


def _get_cik_for_ticker(ticker: str) -> str:
    """
    Resolve a stock ticker to its SEC CIK (Central Index Key).

    Uses SEC's company_tickers.json, which maps all tickers to CIKs.
    The CIK is zero-padded to 10 digits as required by the XBRL API.
    """
    url = "https://www.sec.gov/files/company_tickers.json"
    resp = requests.get(url, headers=SEC_HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    ticker_upper = ticker.upper()
    for entry in data.values():
        if entry.get("ticker", "").upper() == ticker_upper:
            cik = str(entry["cik_str"]).zfill(10)
            logger.info("Resolved %s → CIK %s", ticker, cik)
            return cik

    raise DataUnavailableError(
        source="SEC EDGAR",
        detail=f"CIK not found for ticker '{ticker}'.",
    )


def _extract_fact(
    facts: dict[str, Any],
    concept: str,
    quarter: str,
) -> float | None:
    """
    Extract a single financial fact (e.g., Revenue) for a specific quarter
    from the SEC XBRL company facts payload.

    The SEC data structure is:
        facts -> us-gaap -> {concept} -> units -> USD -> [list of filings]

    Each filing has keys: end, fy (fiscal year), fp (fiscal period like Q1, Q4, FY).
    """
    us_gaap = facts.get("facts", {}).get("us-gaap", {})
    concept_data = us_gaap.get(concept, {})
    units = concept_data.get("units", {})

    # Try USD first, then USD/shares (for EPS)
    entries = units.get("USD") or units.get("USD/shares") or []

    # Normalize quarter format: accept "Q1", "Q1 2024", etc.
    quarter_upper = quarter.upper().strip()
    target_fp = quarter_upper[:2]  # "Q1", "Q2", "Q3", "Q4"
    target_fy = None
    if len(quarter_upper.split()) > 1:
        try:
            target_fy = int(quarter_upper.split()[1])
        except ValueError:
            pass

    # Search from most recent backwards
    for entry in reversed(entries):
        fp = entry.get("fp", "").upper()
        fy = entry.get("fy")

        if fp == target_fp:
            if target_fy is None or fy == target_fy:
                return entry.get("val")

    return None


@cache_tool("earnings", ttl=86400)
def _fetch_earnings_impl(ticker: str, quarter: str) -> dict[str, Any]:
    """
    Internal implementation: resolve CIK, fetch XBRL facts, extract earnings.
    """
    cik = _get_cik_for_ticker(ticker)

    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    resp = requests.get(url, headers=SEC_HEADERS, timeout=20)
    resp.raise_for_status()
    facts = resp.json()

    # Extract the three key financial metrics
    revenue = _extract_fact(facts, "Revenues", quarter)
    if revenue is None:
        # Some companies file under "RevenueFromContractWithCustomerExcludingAssessedTax"
        revenue = _extract_fact(
            facts, "RevenueFromContractWithCustomerExcludingAssessedTax", quarter
        )

    net_income = _extract_fact(facts, "NetIncomeLoss", quarter)
    eps = _extract_fact(facts, "EarningsPerShareBasic", quarter)

    if revenue is None and net_income is None and eps is None:
        raise DataUnavailableError(
            source="SEC EDGAR",
            detail=(
                f"No earnings data found for ticker '{ticker}' in quarter '{quarter}'. "
                "The company may not have filed yet or uses non-standard XBRL tags."
            ),
        )

    return {
        "ticker": ticker.upper(),
        "quarter": quarter.upper(),
        "revenue": revenue,
        "net_income": net_income,
        "eps": eps,
        "source": "SEC EDGAR",
    }


@tool
def get_earnings_report(ticker: str, quarter: str) -> dict[str, Any]:
    """Fetch quarterly earnings data (revenue, net income, EPS) from SEC EDGAR.

    Retrieves financial data from the SEC's XBRL CompanyFacts API for the
    specified ticker and fiscal quarter.

    Args:
        ticker: Stock ticker symbol (e.g., "NVDA", "AAPL", "MSFT").
        quarter: Fiscal quarter string (e.g., "Q1", "Q4", "Q3 2024").
    """
    return fetch_with_retry(_fetch_earnings_impl, ticker, quarter)
