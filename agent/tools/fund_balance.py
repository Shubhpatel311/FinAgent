"""
fund_balance.py — AMFI India Mutual Fund NAV Tool

LangChain @tool that fetches Net Asset Value (NAV) for Indian mutual funds
from the AMFI India public endpoint.

The AMFI endpoint returns a plain-text file (not JSON/XML), which requires
line-by-line parsing. This is intentionally left as text parsing to demonstrate
handling messy real-world data formats.

Returns: { fund_code, fund_name, nav, date, source: "AMFI India" }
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

AMFI_NAV_URL = "https://www.amfiindia.com/spages/NAVAll.txt"


def _parse_amfi_nav(raw_text: str, fund_code: str) -> dict[str, Any] | None:
    """
    Parse the AMFI NAV plain-text response to find a specific fund by code.

    The AMFI file format is:
        Line format for fund entries:
            Scheme Code;ISIN Div Payout/Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date

        Lines that are headers or category separators do NOT follow this format
        and contain fewer semicolons.

    Args:
        raw_text: The full text body from the AMFI endpoint.
        fund_code: The scheme code to search for.

    Returns:
        A dict with fund details if found, else None.
    """
    target_code = fund_code.strip()

    for line in raw_text.splitlines():
        # Fund data lines have at least 4 semicolons
        parts = line.split(";")
        if len(parts) < 5:
            continue

        scheme_code = parts[0].strip()
        if scheme_code == target_code:
            scheme_name = parts[3].strip()
            nav_str = parts[4].strip()
            date_str = parts[5].strip() if len(parts) > 5 else "N/A"

            # Handle "N.A." or blank NAV values
            try:
                nav = float(nav_str)
            except (ValueError, TypeError):
                nav = None

            return {
                "fund_code": target_code,
                "fund_name": scheme_name,
                "nav": nav,
                "date": date_str,
                "source": "AMFI India",
            }

    return None


@cache_tool("fund", ttl=3600)
def _fetch_fund_balance_impl(fund_code: str, date: str) -> dict[str, Any]:
    """
    Internal implementation: fetch the AMFI NAV file and parse for the fund code.

    Note: The AMFI endpoint returns the *latest* NAV for all funds.
    The 'date' parameter is recorded in the response for reference but the
    endpoint does not support historical lookups.
    """
    logger.info("Fetching AMFI NAV data for fund_code=%s", fund_code)

    resp = requests.get(AMFI_NAV_URL, timeout=30)
    resp.raise_for_status()

    result = _parse_amfi_nav(resp.text, fund_code)

    if result is None:
        raise DataUnavailableError(
            source="AMFI India",
            detail=f"Fund code '{fund_code}' not found in AMFI NAV data.",
        )

    # Override date with the one from the actual data (latest available)
    # but keep user's requested date as reference
    result["requested_date"] = date
    return result


@tool
def get_fund_balance(fund_code: str, date: str = "") -> dict[str, Any]:
    """Fetch the latest NAV (Net Asset Value) for an Indian mutual fund.

    Retrieves data from the AMFI India public NAV endpoint by parsing the
    plain-text response to find the fund by its scheme code.

    Args:
        fund_code: AMFI scheme code for the mutual fund (e.g., "119551", "120503").
        date: Reference date for the query (latest NAV is always returned).
    """
    return fetch_with_retry(_fetch_fund_balance_impl, fund_code, date)
