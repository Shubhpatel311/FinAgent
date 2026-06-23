from langchain_core.messages import HumanMessage
from agent.graph import compiled_graph
from agent.report_schema import FinancialReport
import json

# Track threads in memory for the UI (in Upgrade 4 we will move this to a real DB)
TRACKED_THREADS = {}

def get_pending_reviews():
    """Returns a list of threads currently paused waiting for human review."""
    pending = []
    for t_id, data in TRACKED_THREADS.items():
        if data["status"] == "pending":
            pending.append({
                "thread_id": t_id, 
                "query": data["query"],
                "reason": "Agent encountered an error or missing data during tool execution."
            })
    return pending

async def resume_graph(thread_id: str, user_feedback: str) -> dict:
    """Resumes a paused graph with the human's feedback."""
    if thread_id not in TRACKED_THREADS:
        raise ValueError("Thread not found")
        
    config = {"configurable": {"thread_id": thread_id}}
    
    # Inject the human's feedback as a new message so the LLM sees it
    if user_feedback:
        compiled_graph.update_state(config, {"messages": [HumanMessage(content=f"HUMAN REVIEWER OVERRIDE: {user_feedback}")]})
    
    # Resume the graph (passing None continues from the interrupted node)
    final_state = None
    for event in compiled_graph.stream(None, config, stream_mode="values"):
        final_state = event
        
    TRACKED_THREADS[thread_id]["status"] = "completed"
    
    # Parse final output just like orchestrator does
    last_msg = final_state["messages"][-1]
    
    try:
        content = last_msg.content
        
        # Robustly extract JSON if the LLM added conversational padding
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        
        if json_start != -1 and json_end > json_start:
            content = content[json_start:json_end]
            
        report_dict = json.loads(content)
        
        # Build raw data snapshot from tool messages to prevent hallucination flags
        raw_data = {}
        for msg in final_state["messages"]:
            if getattr(msg, "type", "") == "tool":
                try:
                    raw_data[msg.name] = json.loads(msg.content)
                except:
                    raw_data[msg.name] = msg.content
                    
        report_dict["raw_data_snapshot"] = raw_data
        report_dict["query"] = TRACKED_THREADS[thread_id]["query"]
        report_dict["tickers"] = [] # simplified
        if "confidence" not in report_dict:
            report_dict["confidence"] = "high"
            
        return {"status": "completed", "report": report_dict}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": f"Failed to parse JSON after resume: {e}"}
