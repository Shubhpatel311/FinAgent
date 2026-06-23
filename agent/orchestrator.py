import json
import logging
from agent.report_schema import FinancialReport
from agent.graph import compiled_graph
from agent.hitl import TRACKED_THREADS
from database import save_report
from langchain_core.messages import SystemMessage, HumanMessage
import uuid
import json

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a financial analyst agent. Your job is to analyze financial data retrieved by your tools and produce a structured report.

CRITICAL RULES:
1. You must ONLY reason over data returned by the tools. Never generate financial figures, prices, revenues, or any numerical data from your own memory or training data.
2. If a tool returns an error or no data, explicitly state that the data is unavailable. Do NOT estimate, approximate, or fabricate any numbers.
3. Always cite which tool and data source provided each piece of information.
4. If data is missing for any ticker or fund, note it in the risk_flags.
5. You have a retrieve_financial_context tool. Use it when the query involves management commentary, risk factors, strategic guidance, outlook, or any qualitative information. Cite the document source in data_sources.

When producing your final analysis, structure your response as a JSON object with these exact fields:
- trend_summary: A narrative analysis grounded in the tool data
- key_signals: A list of important observations (strings)
- risk_flags: A list of warnings or data gaps (strings)
- confidence: "high" if all data was retrieved successfully, "medium" if some data is partial, "low" if any tool failed entirely

Do NOT include raw data in trend_summary — that goes in raw_data_snapshot (handled automatically).
Focus your analysis on patterns, comparisons, and actionable insights from the retrieved data.
"""

async def run_agent(
    query: str,
    tickers: list[str],
    date_range: str = "1mo",
    report_type: str = "comparison",
    fund_codes: list[str] = None,
) -> FinancialReport | dict:
    """
    Executes the LangGraph autonomous agent.
    """
    if fund_codes is None:
        fund_codes = []

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    TRACKED_THREADS[thread_id] = {"status": "running", "query": query}

    # Prepare inputs
    sys_msg = SystemMessage(content=SYSTEM_PROMPT)
    user_prompt = (
        f"USER QUERY: {query}\n"
        f"TICKERS: {', '.join(tickers)}\n"
        f"DATE RANGE: {date_range}\n"
        f"REPORT TYPE: {report_type}\n"
        f"FUND CODES: {', '.join(fund_codes) if fund_codes else 'None'}\n"
    )
    user_msg = HumanMessage(content=user_prompt)

    logger.info("Starting graph execution for thread %s", thread_id)
    
    # Run the graph
    final_state = None
    for event in compiled_graph.stream({"messages": [sys_msg, user_msg]}, config, stream_mode="values"):
        final_state = event
        
    # Check if the graph interrupted itself for human review
    state_snapshot = compiled_graph.get_state(config)
    if state_snapshot.next and "maybe_review" in state_snapshot.next:
        logger.warning("Graph paused for human review on thread %s", thread_id)
        TRACKED_THREADS[thread_id]["status"] = "pending"
        return {"status": "paused", "thread_id": thread_id, "message": "Graph paused for human review due to data quality issues."}

    TRACKED_THREADS[thread_id]["status"] = "completed"
    
    # Parse output
    last_msg = final_state["messages"][-1]
    
    try:
        content = last_msg.content
        
        # Robustly extract JSON if the LLM added conversational padding
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        
        if json_start != -1 and json_end > json_start:
            content = content[json_start:json_end]
            
        report_dict = json.loads(content)
        
        # Build raw data snapshot from tool messages
        raw_data = {}
        for msg in final_state["messages"]:
            if msg.type == "tool":
                try:
                    raw_data[msg.name] = json.loads(msg.content)
                except:
                    raw_data[msg.name] = msg.content
                    
        report_dict["raw_data_snapshot"] = raw_data
        report_dict["query"] = query
        report_dict["tickers"] = tickers
        if "confidence" not in report_dict:
            report_dict["confidence"] = "high"
            
        return FinancialReport(**report_dict)
        
    except Exception as exc:
        logger.exception("Failed to parse agent output")
        return FinancialReport(
            query=query,
            tickers=tickers,
            trend_summary=last_msg.content,
            key_signals=[],
            risk_flags=[f"System error: Failed to parse output - {str(exc)}"],
            confidence="low",
            raw_data_snapshot={}
        )

import asyncio

async def run_agent_stream(
    query: str,
    tickers: list[str],
    date_range: str = "1mo",
    report_type: str = "comparison",
    fund_codes: list[str] = None,
):
    """
    Executes the LangGraph autonomous agent and streams live events (SSE format).
    """
    if fund_codes is None:
        fund_codes = []

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    TRACKED_THREADS[thread_id] = {"status": "running", "query": query}

    sys_msg = SystemMessage(content=SYSTEM_PROMPT)
    user_prompt = (
        f"USER QUERY: {query}\n"
        f"TICKERS: {', '.join(tickers)}\n"
        f"DATE RANGE: {date_range}\n"
        f"REPORT TYPE: {report_type}\n"
        f"FUND CODES: {', '.join(fund_codes) if fund_codes else 'None'}\n"
    )
    user_msg = HumanMessage(content=user_prompt)

    yield f"data: {json.dumps({'type': 'info', 'content': 'Initializing Agent Graph...'})}\\n\\n"
    await asyncio.sleep(0.1)

    for event in compiled_graph.stream({"messages": [sys_msg, user_msg]}, config, stream_mode="updates"):
        for node_name, state_update in event.items():
            if node_name == "call_model":
                msg = state_update.get("messages", [])[0]
                if msg.tool_calls:
                    tools = [tc["name"] for tc in msg.tool_calls]
                    yield f"data: {json.dumps({'type': 'thought', 'content': f'Decided to use tools: {tools}'})}\\n\\n"
                else:
                    yield f"data: {json.dumps({'type': 'thought', 'content': 'Synthesizing final report...'})}\\n\\n"
            
            elif node_name == "run_tools":
                for msg in state_update.get("messages", []):
                    # msg is ToolMessage
                    yield f"data: {json.dumps({'type': 'tool', 'tool': msg.name, 'content': 'Executed successfully.'})}\\n\\n"
                    
        await asyncio.sleep(0.1)

    state_snapshot = compiled_graph.get_state(config)
    if state_snapshot.next and "maybe_review" in state_snapshot.next:
        TRACKED_THREADS[thread_id]["status"] = "pending"
        yield f"data: {json.dumps({'type': 'paused', 'thread_id': thread_id})}\\n\\n"
        return

    TRACKED_THREADS[thread_id]["status"] = "completed"
    
    # Parse final output manually using the logic we use for run_agent
    try:
        last_msg = state_snapshot.values["messages"][-1]
        content = last_msg.content
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        if json_start != -1 and json_end > json_start:
            content = content[json_start:json_end]
        report_dict = json.loads(content)
        
        raw_data = {}
        for msg in state_snapshot.values["messages"]:
            if getattr(msg, "type", "") == "tool":
                try:
                    raw_data[msg.name] = json.loads(msg.content)
                except:
                    raw_data[msg.name] = msg.content
                    
        report_dict["raw_data_snapshot"] = raw_data
        report_dict["query"] = query
        report_dict["tickers"] = tickers
        if "confidence" not in report_dict:
            report_dict["confidence"] = "high"
            
        report = FinancialReport(**report_dict)
        save_report(report)
        yield f"data: {json.dumps({'type': 'complete', 'report': report.model_dump()})}\\n\\n"
        
    except Exception as exc:
        yield f"data: {json.dumps({'type': 'error', 'content': str(exc)})}\\n\\n"
