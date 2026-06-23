"""
export_routes.py — Export & Chat Follow-Up API Endpoints (Tier 4)

Sub-router for:
  GET  /export/{report_id}  — Download report as PDF
  POST /chat/followup       — Chat follow-up grounded in report context (SSE)
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Export & Chat"])


# ── Request Models ───────────────────────────────────────────────────────────

class ChatFollowUpRequest(BaseModel):
    """Request body for POST /chat/followup."""
    report_id: int = Field(..., description="Database ID of the report to ground the chat in")
    message: str = Field(..., description="Follow-up question", min_length=1)


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/export/{report_id}", summary="Export report as PDF")
async def export_pdf(report_id: int):
    """
    Generate and download a PDF version of a saved report.
    """
    try:
        from database import get_report_by_id
        report_data = get_report_by_id(report_id)

        if report_data is None:
            raise HTTPException(status_code=404, detail=f"Report {report_id} not found")

        from export.pdf_exporter import export_report_pdf
        pdf_bytes = export_report_pdf(report_data)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=finagent_report_{report_id}.pdf"},
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("PDF export failed for report %d", report_id)
        raise HTTPException(status_code=500, detail=f"PDF export failed: {e}")


@router.post("/chat/followup", summary="Chat follow-up grounded in report")
async def chat_followup(request: ChatFollowUpRequest):
    """
    Send a follow-up question grounded in a specific report's context.
    Returns an SSE stream of the LLM's response.

    The system prompt constrains the LLM to answer ONLY from the
    report data provided — no new figures introduced.
    """
    try:
        from database import get_report_by_id
        report_data = get_report_by_id(request.report_id)

        if report_data is None:
            raise HTTPException(status_code=404, detail=f"Report {request.report_id} not found")

        async def stream_response():
            from langchain_groq import ChatGroq
            from langchain_core.messages import SystemMessage, HumanMessage
            from config import get_settings
            import asyncio

            settings = get_settings()
            llm = ChatGroq(
                groq_api_key=settings.GROQ_API_KEY,
                model_name="llama-3.3-70b-versatile",
                temperature=0.1,
            )

            # Build grounded system prompt
            report_context = json.dumps(report_data, indent=2, default=str)[:4000]
            system_prompt = (
                "You are a financial analysis assistant. Answer ONLY from the report data provided. "
                "Do not introduce new figures, prices, or data that is not in the report. "
                "If the answer is not in the report, say so explicitly.\n\n"
                f"REPORT DATA:\n{report_context}"
            )

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=request.message),
            ]

            response = llm.invoke(messages)
            # Stream the response in chunks for SSE
            content = response.content
            chunk_size = 50  # characters per chunk
            for i in range(0, len(content), chunk_size):
                chunk = content[i:i + chunk_size]
                yield f"data: {json.dumps({'type': 'chunk', 'content': chunk})}\n\n"
                await asyncio.sleep(0.02)

            yield f"data: {json.dumps({'type': 'done', 'content': ''})}\n\n"

        return StreamingResponse(stream_response(), media_type="text/event-stream")

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Chat followup failed")
        raise HTTPException(status_code=500, detail=f"Chat followup failed: {e}")
