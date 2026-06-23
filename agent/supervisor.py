"""
supervisor.py — Multi-Agent Supervisor (LangGraph StateGraph)

Orchestrates three specialized sub-agents:
  1. market_agent  — retrieves live market data + fund NAVs
  2. earnings_agent — retrieves SEC earnings + RAG context
  3. risk_agent    — assesses sentiment + anomalies (runs after 1 & 2)

Uses LangGraph's Send API for parallel fan-out of market & earnings agents,
then sequentially runs the risk agent with combined context.

Exposes:
    run_supervisor(payload, thread_id) -> FinancialReport
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, TypedDict

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

from agent.report_schema import FinancialReport
from agent.sub_agents.market_agent import run_market_agent
from agent.sub_agents.earnings_agent import run_earnings_agent
from agent.sub_agents.risk_agent import run_risk_agent

logger = logging.getLogger(__name__)

# ── Checkpoint DB (separate from the main graph) ────────────────────────────
_conn = sqlite3.connect("checkpoints_multi.db", check_same_thread=False)
_memory = SqliteSaver(_conn)


# ── State Schema ─────────────────────────────────────────────────────────────

class SupervisorState(TypedDict):
    """State passed through the supervisor graph."""
    # Input fields
    query: str
    tickers: list[str]
    date_range: str
    report_type: str
    fund_codes: list[str]

    # Accumulated results from sub-agents
    market_result: dict[str, Any]
    earnings_result: dict[str, Any]
    risk_result: dict[str, Any]

    # Final output
    report: dict[str, Any]
    agents_used: list[str]


# ── Graph Nodes ──────────────────────────────────────────────────────────────

def run_parallel_agents(state: SupervisorState) -> dict:
    """
    Runs market_agent and earnings_agent in parallel using asyncio.gather.
    """
    tickers = state["tickers"]
    date_range = state.get("date_range", "1mo")
    fund_codes = state.get("fund_codes", [])
    query = state.get("query", "")

    async def _parallel():
        market_task = run_market_agent(
            tickers=tickers,
            date_range=date_range,
            fund_codes=fund_codes,
        )
        earnings_task = run_earnings_agent(
            query=query,
            tickers=tickers,
        )
        market_res, earnings_res = await asyncio.gather(
            market_task, earnings_task, return_exceptions=True
        )

        # Handle exceptions gracefully
        if isinstance(market_res, Exception):
            logger.error("Market agent failed: %s", market_res)
            market_res = {
                "market_data": {},
                "fund_data": {},
                "agent": "market_agent",
                "sources": [],
            }
        if isinstance(earnings_res, Exception):
            logger.error("Earnings agent failed: %s", earnings_res)
            earnings_res = {
                "earnings_data": {},
                "rag_context": {},
                "agent": "earnings_agent",
                "sources": [],
            }

        return market_res, earnings_res

    # Run the async tasks
    loop = None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        pass

    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            market_res, earnings_res = pool.submit(
                lambda: asyncio.run(_parallel())
            ).result()
    else:
        market_res, earnings_res = asyncio.run(_parallel())

    agents_used = [market_res.get("agent", "market_agent"),
                   earnings_res.get("agent", "earnings_agent")]

    return {
        "market_result": market_res,
        "earnings_result": earnings_res,
        "agents_used": agents_used,
    }


def run_risk_assessment(state: SupervisorState) -> dict:
    """
    Runs the risk_agent AFTER market and earnings agents have completed.
    Passes their results as context.
    """
    tickers = state["tickers"]
    market_result = state.get("market_result", {})
    earnings_result = state.get("earnings_result", {})

    async def _run():
        return await run_risk_agent(
            tickers=tickers,
            market_data=market_result.get("market_data", {}),
            earnings_data=earnings_result.get("earnings_data", {}),
        )

    loop = None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        pass

    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            risk_res = pool.submit(lambda: asyncio.run(_run())).result()
    else:
        risk_res = asyncio.run(_run())

    agents_used = state.get("agents_used", [])
    agents_used.append(risk_res.get("agent", "risk_agent"))

    return {
        "risk_result": risk_res,
        "agents_used": agents_used,
    }


def generate_report(state: SupervisorState) -> dict:
    """
    Assembles the final FinancialReport from all sub-agent outputs.
    """
    query = state["query"]
    tickers = state["tickers"]
    market_result = state.get("market_result", {})
    earnings_result = state.get("earnings_result", {})
    risk_result = state.get("risk_result", {})

    # Merge all sources
    all_sources = []
    all_sources.extend(market_result.get("sources", []))
    all_sources.extend(earnings_result.get("sources", []))
    all_sources.extend(risk_result.get("sources", []))

    # Build raw data snapshot
    raw_data = {}
    for ticker, data in market_result.get("market_data", {}).items():
        raw_data[f"market_{ticker}"] = data
    for code, data in market_result.get("fund_data", {}).items():
        raw_data[f"fund_{code}"] = data
    for ticker, data in earnings_result.get("earnings_data", {}).items():
        raw_data[f"earnings_{ticker}"] = data
    for ticker, data in earnings_result.get("rag_context", {}).items():
        raw_data[f"rag_{ticker}"] = data
    for ticker, data in risk_result.get("news_signals", {}).items():
        raw_data[f"news_{ticker}"] = data

    # Build key signals from market data
    key_signals = []
    for ticker, data in market_result.get("market_data", {}).items():
        if isinstance(data, dict) and "pct_change" in data:
            direction = "up" if data["pct_change"] > 0 else "down"
            key_signals.append(
                f"{ticker}: {direction} {abs(data['pct_change']):.2f}% "
                f"(close: ${data.get('close', 'N/A')})"
            )

    # Collect risk flags
    risk_flags = risk_result.get("risk_flags", [])

    # Determine confidence
    has_market = bool(market_result.get("market_data"))
    has_earnings = bool(earnings_result.get("earnings_data"))
    if has_market and has_earnings:
        confidence = "high"
    elif has_market or has_earnings:
        confidence = "medium"
    else:
        confidence = "low"

    # Build trend summary
    summary_parts = []
    summary_parts.append(f"Multi-agent analysis for {', '.join(tickers)}.")

    if market_result.get("market_data"):
        summary_parts.append("Market data was successfully retrieved.")
    else:
        summary_parts.append("Market data retrieval had issues.")

    if earnings_result.get("earnings_data"):
        summary_parts.append("Earnings data was successfully retrieved from SEC EDGAR.")
    else:
        summary_parts.append("Earnings data was not available or had issues.")

    if risk_result.get("news_signals"):
        summary_parts.append("News sentiment analysis was performed.")

    if risk_flags:
        summary_parts.append(f"Identified {len(risk_flags)} risk flag(s).")

    report_dict = {
        "query": query,
        "tickers": tickers,
        "date_generated": datetime.now(timezone.utc).isoformat(),
        "data_sources": list(set(all_sources)),
        "trend_summary": " ".join(summary_parts),
        "key_signals": key_signals,
        "risk_flags": risk_flags,
        "raw_data_snapshot": raw_data,
        "confidence": confidence,
    }

    return {"report": report_dict}


# ── Build the Supervisor Graph ───────────────────────────────────────────────

_workflow = StateGraph(SupervisorState)

_workflow.add_node("parallel_agents", run_parallel_agents)
_workflow.add_node("risk_assessment", run_risk_assessment)
_workflow.add_node("generate_report", generate_report)

_workflow.set_entry_point("parallel_agents")
_workflow.add_edge("parallel_agents", "risk_assessment")
_workflow.add_edge("risk_assessment", "generate_report")
_workflow.add_edge("generate_report", END)

supervisor_graph = _workflow.compile(checkpointer=_memory)


# ── Public API ───────────────────────────────────────────────────────────────

def run_supervisor(
    payload: dict[str, Any],
    thread_id: str | None = None,
) -> FinancialReport:
    """
    Run the multi-agent supervisor pipeline.

    Args:
        payload: Dict with keys: query, tickers, date_range, report_type, fund_codes
        thread_id: Optional thread ID for checkpointing. Auto-generated if None.

    Returns:
        A fully assembled FinancialReport.
    """
    if thread_id is None:
        thread_id = str(uuid.uuid4())

    config = {"configurable": {"thread_id": thread_id}}

    initial_state: SupervisorState = {
        "query": payload["query"],
        "tickers": payload["tickers"],
        "date_range": payload.get("date_range", "1mo"),
        "report_type": payload.get("report_type", "comparison"),
        "fund_codes": payload.get("fund_codes", []),
        "market_result": {},
        "earnings_result": {},
        "risk_result": {},
        "report": {},
        "agents_used": [],
    }

    logger.info("Starting supervisor pipeline for thread %s", thread_id)

    # Stream through the graph to get the final state
    final_state = None
    for event in supervisor_graph.stream(initial_state, config, stream_mode="values"):
        final_state = event

    if final_state is None:
        raise RuntimeError("Supervisor graph produced no output")

    report_dict = final_state["report"]
    report = FinancialReport(**report_dict)

    logger.info(
        "Supervisor complete — thread=%s, confidence=%s, agents=%s",
        thread_id, report.confidence, final_state.get("agents_used", []),
    )

    return report, thread_id, final_state.get("agents_used", [])
