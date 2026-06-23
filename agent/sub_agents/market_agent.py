"""
market_agent.py — Market Data Sub-Agent

AgentExecutor that uses get_market_data + get_fund_balance tools to retrieve
live market prices and mutual fund NAVs. Returns a structured result dict
for the supervisor to merge into the final FinancialReport.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_groq import ChatGroq

from agent.tools.market_data import get_market_data
from agent.tools.fund_balance import get_fund_balance
from config import get_settings

logger = logging.getLogger(__name__)

MARKET_SYSTEM_PROMPT = """\
You are a market data specialist agent. Your ONLY job is to:
1. Call the get_market_data tool for each ticker provided.
2. Call the get_fund_balance tool for each fund code provided.
3. Summarize the retrieved data.

RULES:
- ONLY use data returned by the tools. Never fabricate numbers.
- If a tool returns an error, note it honestly.
- Return your findings as a JSON object with keys:
  - market_summary: string narrative of what you found
  - tickers_analyzed: list of tickers you retrieved data for
  - data_gaps: list of tickers/funds that failed
"""

TOOLS = [get_market_data, get_fund_balance]


async def run_market_agent(
    tickers: list[str],
    date_range: str = "1mo",
    fund_codes: list[str] | None = None,
) -> dict[str, Any]:
    """
    Execute the market data sub-agent.

    Returns:
        {
            "market_data": dict of raw tool outputs keyed by ticker,
            "fund_data": dict of raw tool outputs keyed by fund code,
            "agent": "market_agent",
            "sources": list of source strings,
        }
    """
    if fund_codes is None:
        fund_codes = []

    settings = get_settings()
    llm = ChatGroq(
        groq_api_key=settings.GROQ_API_KEY,
        model_name="llama-3.3-70b-versatile",
        temperature=0.1,
    )
    llm_with_tools = llm.bind_tools(TOOLS)

    user_prompt = (
        f"Retrieve market data for these tickers: {', '.join(tickers)}.\n"
        f"Date range: {date_range}\n"
    )
    if fund_codes:
        user_prompt += f"Also retrieve fund NAV for these fund codes: {', '.join(fund_codes)}\n"

    messages = [
        SystemMessage(content=MARKET_SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ]

    # Tool-calling loop (max 5 iterations to prevent runaway)
    market_data: dict[str, Any] = {}
    fund_data: dict[str, Any] = {}
    sources: list[str] = []
    tool_map = {t.name: t for t in TOOLS}

    for _ in range(5):
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            break

        from langchain_core.messages import ToolMessage

        for tc in response.tool_calls:
            tool_name = tc["name"]
            tool_args = tc["args"]
            try:
                result = tool_map[tool_name].invoke(tool_args)
                result_str = json.dumps(result) if isinstance(result, dict) else str(result)

                # Categorize the result
                if tool_name == "get_market_data":
                    ticker = tool_args.get("ticker", "unknown")
                    market_data[ticker.upper()] = result
                    if isinstance(result, dict) and result.get("source"):
                        sources.append(result["source"])
                elif tool_name == "get_fund_balance":
                    code = tool_args.get("fund_code", "unknown")
                    fund_data[code] = result
                    if isinstance(result, dict) and result.get("source"):
                        sources.append(result["source"])
            except Exception as e:
                result_str = json.dumps({"error": True, "message": str(e)})

            messages.append(ToolMessage(
                tool_call_id=tc["id"],
                name=tool_name,
                content=result_str,
            ))

    logger.info(
        "Market agent completed — %d tickers, %d funds",
        len(market_data), len(fund_data),
    )

    return {
        "market_data": market_data,
        "fund_data": fund_data,
        "agent": "market_agent",
        "sources": list(set(sources)),
    }
