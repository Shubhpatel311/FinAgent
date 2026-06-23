"""
earnings_agent.py — Earnings & RAG Sub-Agent

AgentExecutor that uses get_earnings_report + retrieve_financial_context tools
to fetch SEC earnings data and qualitative context from ingested documents.
Returns a structured result dict for the supervisor.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_groq import ChatGroq

from agent.tools.earnings import get_earnings_report
from rag.retriever import retrieve_financial_context
from config import get_settings

logger = logging.getLogger(__name__)

EARNINGS_SYSTEM_PROMPT = """\
You are an earnings analysis specialist agent. Your ONLY job is to:
1. Call the get_earnings_report tool for each ticker to get revenue, net income, and EPS.
2. Call the retrieve_financial_context tool to find qualitative information from ingested filings.
3. Summarize what you found.

RULES:
- ONLY use data returned by the tools. Never fabricate numbers.
- If a tool returns an error or no data, note it honestly.
- Return your findings as a JSON object with keys:
  - earnings_summary: string narrative of what you found
  - tickers_analyzed: list of tickers you retrieved data for
  - data_gaps: list of tickers that had missing or partial data
"""

TOOLS = [get_earnings_report, retrieve_financial_context]


async def run_earnings_agent(
    query: str,
    tickers: list[str],
    quarter: str = "Q4",
) -> dict[str, Any]:
    """
    Execute the earnings sub-agent.

    Returns:
        {
            "earnings_data": dict of raw earnings keyed by ticker,
            "rag_context": dict of RAG results keyed by ticker,
            "agent": "earnings_agent",
            "sources": list of source strings,
        }
    """
    settings = get_settings()
    llm = ChatGroq(
        groq_api_key=settings.GROQ_API_KEY,
        model_name="llama-3.3-70b-versatile",
        temperature=0.1,
    )
    llm_with_tools = llm.bind_tools(TOOLS)

    user_prompt = (
        f"Retrieve earnings data for these tickers: {', '.join(tickers)}.\n"
        f"Quarter: {quarter}\n"
        f"Also search for qualitative context related to: {query}\n"
    )

    messages = [
        SystemMessage(content=EARNINGS_SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ]

    earnings_data: dict[str, Any] = {}
    rag_context: dict[str, Any] = {}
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

                if tool_name == "get_earnings_report":
                    ticker = tool_args.get("ticker", "unknown")
                    earnings_data[ticker.upper()] = result
                    if isinstance(result, dict) and result.get("source"):
                        sources.append(result["source"])
                elif tool_name == "retrieve_financial_context":
                    ticker = tool_args.get("ticker", "unknown")
                    rag_context[ticker.upper()] = result
                    if isinstance(result, dict):
                        sources.extend(result.get("sources", []))
            except Exception as e:
                result_str = json.dumps({"error": True, "message": str(e)})

            messages.append(ToolMessage(
                tool_call_id=tc["id"],
                name=tool_name,
                content=result_str,
            ))

    logger.info(
        "Earnings agent completed — %d earnings, %d RAG contexts",
        len(earnings_data), len(rag_context),
    )

    return {
        "earnings_data": earnings_data,
        "rag_context": rag_context,
        "agent": "earnings_agent",
        "sources": list(set(sources)),
    }
