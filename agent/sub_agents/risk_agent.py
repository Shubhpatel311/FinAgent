"""
risk_agent.py — Risk Assessment Sub-Agent

AgentExecutor that uses get_news_sentiment + detect_anomalies tools to assess
risk factors. Gracefully handles ImportError if Tier 2/3 tools are not yet
available by falling back to stub implementations.

Returns a structured result dict for the supervisor.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq

from config import get_settings

logger = logging.getLogger(__name__)

# ── Graceful tool imports (Tier 2 / Tier 3 may not be installed yet) ─────────

try:
    from agent.tools.news_sentiment import get_news_sentiment as _news_tool
    _has_news = True
except ImportError:
    _has_news = False

try:
    from agent.tools.anomaly_tool import detect_anomalies_tool as _anomaly_tool
    _has_anomaly = True
except ImportError:
    _has_anomaly = False


# ── Stub tools (used when real tools are not available) ──────────────────────

@tool
def get_news_sentiment_stub(ticker: str, days: int = 1) -> dict:
    """Stub: Returns a placeholder when the news sentiment tool is not installed.

    Args:
        ticker: Stock ticker symbol.
        days: Number of days to look back for news.
    """
    return {
        "ticker": ticker.upper(),
        "headlines_analyzed": 0,
        "dominant_sentiment": "unavailable",
        "sentiment_score": 0.0,
        "sample_headlines": [],
        "positive": 0, "negative": 0, "neutral": 0,
        "source": "stub — news_sentiment tool not installed",
    }


@tool
def detect_anomalies_stub(ticker: str, window_days: int = 90) -> dict:
    """Stub: Returns a placeholder when the anomaly detection tool is not installed.

    Args:
        ticker: Stock ticker symbol.
        window_days: Number of days to analyze.
    """
    return {
        "ticker": ticker.upper(),
        "anomalies_detected": 0,
        "anomaly_dates": [],
        "anomaly_scores": [],
        "latest_is_anomaly": False,
        "severity": "none",
        "source": "stub — anomaly_tool not installed",
    }


# ── Select real or stub tools ────────────────────────────────────────────────

news_tool = _news_tool if _has_news else get_news_sentiment_stub
anomaly_tool = _anomaly_tool if _has_anomaly else detect_anomalies_stub

TOOLS = [news_tool, anomaly_tool]

RISK_SYSTEM_PROMPT = """\
You are a risk assessment specialist agent. Your ONLY job is to:
1. Call the get_news_sentiment tool (or its stub) for each ticker to gauge market sentiment.
2. Call the detect_anomalies tool (or its stub) for each ticker to find anomalous price/volume patterns.
3. Based on the market_data and earnings_data provided in context, identify risk factors.
4. Summarize risk flags.

RULES:
- ONLY use data returned by the tools and the context provided. Never fabricate.
- If a tool returns stub/unavailable data, note it as a limitation.
- Return your findings as a JSON object with keys:
  - risk_summary: string narrative of risks identified
  - risk_flags: list of specific risk warnings
  - data_gaps: list of analyses that could not be completed
"""


async def run_risk_agent(
    tickers: list[str],
    market_data: dict[str, Any] | None = None,
    earnings_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Execute the risk assessment sub-agent.

    This agent runs AFTER market and earnings agents, receiving their
    outputs as context.

    Returns:
        {
            "risk_flags": list of risk flag strings,
            "news_signals": dict of sentiment data keyed by ticker,
            "agent": "risk_agent",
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

    context_parts = [f"Analyze risks for tickers: {', '.join(tickers)}\n"]
    if market_data:
        context_parts.append(f"Market data context:\n{json.dumps(market_data, indent=2, default=str)[:2000]}\n")
    if earnings_data:
        context_parts.append(f"Earnings data context:\n{json.dumps(earnings_data, indent=2, default=str)[:2000]}\n")

    messages = [
        SystemMessage(content=RISK_SYSTEM_PROMPT),
        HumanMessage(content="\n".join(context_parts)),
    ]

    news_signals: dict[str, Any] = {}
    risk_flags: list[str] = []
    sources: list[str] = []
    tool_map = {t.name: t for t in TOOLS}

    for _ in range(5):
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            # Extract risk flags from the final response
            try:
                content = response.content
                json_start = content.find("{")
                json_end = content.rfind("}") + 1
                if json_start != -1 and json_end > json_start:
                    parsed = json.loads(content[json_start:json_end])
                    risk_flags = parsed.get("risk_flags", [])
            except (json.JSONDecodeError, Exception):
                pass
            break

        from langchain_core.messages import ToolMessage

        for tc in response.tool_calls:
            tool_name = tc["name"]
            tool_args = tc["args"]
            try:
                result = tool_map[tool_name].invoke(tool_args)
                result_str = json.dumps(result) if isinstance(result, dict) else str(result)

                if "sentiment" in tool_name or "news" in tool_name:
                    ticker = tool_args.get("ticker", "unknown")
                    news_signals[ticker.upper()] = result
                    if isinstance(result, dict) and result.get("source"):
                        sources.append(result["source"])
                elif "anomal" in tool_name:
                    ticker = tool_args.get("ticker", "unknown")
                    if isinstance(result, dict):
                        if result.get("latest_is_anomaly"):
                            risk_flags.append(
                                f"Anomaly detected for {ticker.upper()}: severity={result.get('severity', 'unknown')}"
                            )
                        if result.get("source"):
                            sources.append(result["source"])
            except Exception as e:
                result_str = json.dumps({"error": True, "message": str(e)})

            messages.append(ToolMessage(
                tool_call_id=tc["id"],
                name=tool_name,
                content=result_str,
            ))

    logger.info(
        "Risk agent completed — %d flags, %d news signals",
        len(risk_flags), len(news_signals),
    )

    return {
        "risk_flags": risk_flags,
        "news_signals": news_signals,
        "agent": "risk_agent",
        "sources": list(set(sources)),
    }
