import operator
import json
import sqlite3
from typing import Annotated, Sequence, TypedDict

from langchain_core.messages import BaseMessage, ToolMessage, AIMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_groq import ChatGroq

from config import get_settings
from agent.tools.market_data import get_market_data
from agent.tools.earnings import get_earnings_report
from agent.tools.fund_balance import get_fund_balance
from agent.tools.news_sentiment import get_news_sentiment
from rag.retriever import retrieve_financial_context

# Initialize memory checkpointer
conn = sqlite3.connect("checkpoints.db", check_same_thread=False)
memory = SqliteSaver(conn)

tools = [get_market_data, get_earnings_report, get_fund_balance, retrieve_financial_context, get_news_sentiment]
tool_map = {t.name: t for t in tools}

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    needs_review: bool

def call_model(state: AgentState):
    settings = get_settings()
    llm = ChatGroq(
        groq_api_key=settings.GROQ_API_KEY,
        model_name="llama-3.3-70b-versatile",
        temperature=0.1,
    )
    llm_with_tools = llm.bind_tools(tools)
    response = llm_with_tools.invoke(state["messages"])
    return {"messages": [response]}

def run_tools(state: AgentState):
    last_message = state["messages"][-1]
    
    tool_messages = []
    needs_review = False
    
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        
        try:
            tool_fn = tool_map[tool_name]
            result = tool_fn.invoke(tool_args)
            
            # Simple heuristic: if result is empty or contains "error", flag for review
            if not result or (isinstance(result, str) and "error" in result.lower()) or (isinstance(result, dict) and result.get("error")):
                needs_review = True
        except Exception as e:
            result = f"Error executing tool: {str(e)}"
            needs_review = True
            
        tool_messages.append(ToolMessage(
            tool_call_id=tool_call["id"],
            name=tool_name,
            content=json.dumps(result) if isinstance(result, dict) else str(result)
        ))
        
    return {"messages": tool_messages, "needs_review": needs_review}

def should_continue(state: AgentState):
    last_message = state["messages"][-1]
    # If there are no tool calls, the LLM has finished its thought process
    if not last_message.tool_calls:
        return "verify_report"
    return "run_tools"

def check_review(state: AgentState):
    if state.get("needs_review"):
        return "maybe_review"
    return "call_model"

def maybe_review(state: AgentState):
    # Dummy node. LangGraph interrupts BEFORE executing this node.
    # When the user resumes, execution starts here and instantly flows back to the model.
    return {"needs_review": False} # reset flag

from security.verification import apply_verification

# Build the graph
workflow = StateGraph(AgentState)

workflow.add_node("call_model", call_model)
workflow.add_node("run_tools", run_tools)
workflow.add_node("maybe_review", maybe_review)
workflow.add_node("verify_report", apply_verification)

workflow.set_entry_point("call_model")
workflow.add_conditional_edges("call_model", should_continue)
workflow.add_edge("verify_report", END)
workflow.add_conditional_edges("run_tools", check_review)
workflow.add_edge("maybe_review", "call_model")

# Compile with interrupt
compiled_graph = workflow.compile(
    checkpointer=memory,
    interrupt_before=["maybe_review"]
)
