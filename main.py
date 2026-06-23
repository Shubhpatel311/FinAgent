"""
main.py — FastAPI Application Entry Point

Provides:
- POST /analyze: Accepts a financial analysis request, runs the agent, returns a structured report.
- GET /health: Health check endpoint for load balancers and monitoring.
- CORS middleware for frontend integration.
- Structured error handling with proper HTTP status codes.
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent.orchestrator import run_agent, run_agent_stream
from agent.report_schema import FinancialReport
from agent.supervisor import run_supervisor
from agent.hitl import get_pending_reviews, resume_graph
from rag.ingestor import ingest_document

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from security.audit import AuditLoggingMiddleware

# Initialize rate limiter
limiter = Limiter(key_func=get_remote_address)
from database import init_db, save_report, get_all_reports
from config import get_settings
from agent.tools.websocket_feed import WebSocketManager, background_price_feed
from routes.ml_routes import router as ml_router
from routes.export_routes import router as export_router
from auth.router import router as auth_router

# ── Logging Setup ────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-25s | %(levelname)-7s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── FastAPI App ──────────────────────────────────────────────────────────────
# Load settings
settings = get_settings()

# Initialize the database table
init_db()

# WebSocket manager for live price feeds (Tier 2)
ws_manager = WebSocketManager()

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Autonomous Financial Reasoning & Data Agent — "
        "retrieves live financial data, reasons over it with a grounded LLM, "
        "and outputs a structured JSON report with zero hallucinated figures."
    ),
    version="1.0.0",
)

# Add rate limiter to app
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── Security Middleware (Tier 6) ─────────────────────────────────────────────
app.add_middleware(AuditLoggingMiddleware)

# ── CORS Middleware ──────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*", "http://localhost:5173"],  # In production, restrict to your frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static Files ─────────────────────────────────────────────────────────────
import os
os.makedirs("frontend/dist", exist_ok=True) # Ensure directory exists so FastAPI doesn't crash
app.mount("/app", StaticFiles(directory="frontend/dist", html=True), name="frontend")

# ── Include Sub-Routers ──────────────────────────────────────────────────────
app.include_router(ml_router)  # Tier 3: /forecast, /anomaly, /portfolio/optimize, /risk-metrics
app.include_router(auth_router)  # Tier 4: /auth/register, /auth/login, /auth/me, /auth/watchlist
app.include_router(export_router)  # Tier 4: /export/{report_id}, /chat/followup

# ── Metrics (Tier 5) ─────────────────────────────────────────────────────────
try:
    from prometheus_client import make_asgi_app
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)
except ImportError:
    logger.warning("prometheus_client not installed, /metrics endpoint disabled")


# ── Request / Response Models ────────────────────────────────────────────────


class AnalyzeRequest(BaseModel):
    """Request body for the POST /analyze endpoint."""

    query: str = Field(
        ...,
        description="Natural-language financial analysis question.",
        min_length=5,
        examples=["Compare recent performance of NVDA and MSFT"],
    )

    tickers: list[str] = Field(
        ...,
        description="List of stock ticker symbols to analyze.",
        min_length=1,
        examples=[["NVDA", "MSFT"]],
    )

    date_range: str = Field(
        default="1mo",
        description="Time period for market data (e.g., '1d', '5d', '1mo', '3mo', '1y').",
        examples=["1mo"],
    )

    report_type: Literal["comparison", "trend", "risk_scan"] = Field(
        default="comparison",
        description="Type of analysis to perform.",
    )

    fund_codes: list[str] = Field(
        default_factory=list,
        description="Optional AMFI fund scheme codes for Indian mutual fund NAV lookup.",
        examples=[["119551"]],
    )


class HealthResponse(BaseModel):
    """Response body for the GET /health endpoint."""
    status: str = "ok"
    service: str = "FinAgent"
    version: str = "1.0.0"


class ResumeRequest(BaseModel):
    """Request body for the POST /resume endpoint."""
    feedback: str = ""

class IngestRequest(BaseModel):
    """Request body for the POST /ingest endpoint."""
    file_path: str
    ticker: str
    doc_type: str = "10-K"


class ErrorResponse(BaseModel):
    """Structured error response."""
    error: bool = True
    message: str
    detail: str | None = None


# ── Endpoints ────────────────────────────────────────────────────────────────


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """
    Health check endpoint for load balancers and monitoring systems.

    Returns a simple status object indicating the service is running.
    """
    return HealthResponse()


@app.post("/ingest", tags=["RAG"])
def ingest(request: IngestRequest):
    """
    Ingests a PDF document into the ChromaDB vector store.
    """
    try:
        chunks_stored = ingest_document(
            file_path=request.file_path,
            ticker=request.ticker,
            doc_type=request.doc_type
        )
        return {
            "status": "success",
            "chunks_stored": chunks_stored,
            "ticker": request.ticker
        }
    except Exception as e:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=400, detail=str(e))



@app.get("/pending-reviews", tags=["HITL"])
async def pending_reviews():
    """Returns a list of threads waiting for human review."""
    return get_pending_reviews()


@app.post("/resume/{thread_id}", tags=["HITL"])
async def resume(thread_id: str, request: ResumeRequest):
    """Resumes a paused graph with human feedback."""
    try:
        result = await resume_graph(thread_id, request.feedback)
        # If successfully generated a report, save it!
        if result.get("status") == "completed" and "report" in result:
            await save_report(FinancialReport(**result["report"]))
            
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Resume failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/history", tags=["History"])
async def get_history():
    """Fetches all past generated reports from the MongoDB database."""
    return await get_all_reports()


@app.post(
    "/analyze",
    tags=["Analysis"],
    summary="Run financial analysis (LangGraph)",
    description=(
        "Submit a financial analysis request. The agent will autonomously "
        "retrieve data from multiple sources, reason over it, and return "
        "a structured report with citations and confidence scoring."
    ),
)
@limiter.limit("5/minute")
async def analyze(request: Request, body: AnalyzeRequest):
    """
    Execute the financial reasoning agent.

    This endpoint:
    1. Validates the request using the AnalyzeRequest Pydantic model.
    2. Passes the request to the agent orchestrator.
    3. The agent autonomously selects and calls tools (market data, earnings, fund balance).
    4. Returns a FinancialReport with trend analysis, signals, risk flags, and raw data.

    Raises:
        HTTPException 500: If the agent encounters an unrecoverable error.
    """
    logger.info(
        "Analyze request — query=%r, tickers=%s, report_type=%s",
        body.query,
        body.tickers,
        body.report_type,
    )

    try:
        report = await run_agent(
            query=body.query,
            tickers=body.tickers,
            date_range=body.date_range,
            report_type=body.report_type,
            fund_codes=body.fund_codes,
        )

        if isinstance(report, dict):
            logger.info("Analysis paused for human review — thread_id=%s", report.get("thread_id"))
            return report

        logger.info(
            "Analysis complete — confidence=%s, signals=%d",
            report.confidence,
            len(report.key_signals),
        )

        # Tier 4: Save to database for history
        await save_report(report)

        return report

    except Exception as exc:
        logger.exception("Unhandled error in /analyze endpoint")
        raise HTTPException(
            status_code=500,
            detail=f"Agent execution failed: {str(exc)}",
        ) from exc


@app.post("/analyze/stream", tags=["Analysis"])
@limiter.limit("5/minute")
async def analyze_stream(request: Request, body: AnalyzeRequest):
    """
    Executes the agent and streams the events live via Server-Sent Events (SSE).
    """
    logger.info("Analyze STREAM request — query=%r", body.query)
    
    return StreamingResponse(
        run_agent_stream(
            query=body.query,
            tickers=body.tickers,
            date_range=body.date_range,
            report_type=body.report_type,
            fund_codes=body.fund_codes,
        ),
        media_type="text/event-stream",
    )


@app.post(
    "/analyze/multi",
    tags=["Analysis"],
    summary="Run multi-agent financial analysis",
    description=(
        "Submit a financial analysis request to the multi-agent supervisor. "
        "Three specialized sub-agents (market, earnings, risk) run in parallel "
        "and produce a unified structured report."
    ),
)
@limiter.limit("5/minute")
async def analyze_multi(request: Request, body: AnalyzeRequest):
    """
    Execute the multi-agent supervisor pipeline.

    This endpoint:
    1. Dispatches market_agent and earnings_agent in parallel.
    2. Runs risk_agent with combined context from both.
    3. Assembles and returns a unified FinancialReport.

    Does NOT touch /analyze or /analyze/stream.
    """
    logger.info(
        "Multi-agent request — query=%r, tickers=%s",
        body.query, body.tickers,
    )

    try:
        payload = {
            "query": body.query,
            "tickers": body.tickers,
            "date_range": body.date_range,
            "report_type": body.report_type,
            "fund_codes": body.fund_codes,
        }

        report, thread_id, agents_used = run_supervisor(
            payload=payload,
            thread_id=f"multi_{id(body)}"
        )

        logger.info(
            "Multi-agent analysis complete — confidence=%s, agents=%s",
            report.confidence, agents_used,
        )

        # Save to database
        await save_report(report)

        return {
            "thread_id": thread_id,
            "status": "completed",
            "report": report.model_dump(),
            "agents_used": agents_used,
        }

    except Exception as exc:
        logger.exception("Unhandled error in /analyze/multi endpoint")
        raise HTTPException(
            status_code=500,
            detail=f"Multi-agent execution failed: {str(exc)}",
        ) from exc


# ── WebSocket — Live Price Feed (Tier 2) ─────────────────────────────────────


@app.websocket("/ws/prices")
async def websocket_prices(websocket: WebSocket):
    """
    WebSocket endpoint for live price streaming.

    Connect with: ws://host/ws/prices?tickers=NVDA,MSFT,AAPL
    Broadcasts price updates every 5 seconds.
    """
    tickers_param = websocket.query_params.get("tickers", "")
    tickers = [t.strip().upper() for t in tickers_param.split(",") if t.strip()]

    if not tickers:
        await websocket.close(code=1008, reason="No tickers provided")
        return

    await ws_manager.connect(websocket)

    import asyncio
    feed_task = asyncio.create_task(
        background_price_feed(ws_manager, tickers)
    )

    try:
        while True:
            # Keep connection alive, listen for client messages
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
    finally:
        feed_task.cancel()


# ── ML & Standout Features ───────────────────────────────────────────────────

from agent.ml.backtester import run_backtest

@app.post("/backtest", tags=["ML Engine"])
async def backtest_endpoint(req: dict):
    """
    Run a historical simulation of the agent's pre-market signals.
    Expected body: {"tickers": ["RELIANCE.NS", "TCS.NS"], "start_date": "2023-01-01", "end_date": "2024-01-01"}
    """
    try:
        result = run_backtest(req["tickers"], req.get("start_date"), req.get("end_date"))
        return result
    except Exception as e:
        logger.exception("Backtest failed")
        raise HTTPException(status_code=500, detail=str(e))

from agent.ml.explainer import explain_prediction

@app.post("/explain", tags=["ML Engine"])
async def explain_endpoint(req: dict):
    """
    Get SHAP explainability for a prediction.
    Expected body: {"ticker": "RELIANCE.NS", "features": {"rsi": 65, "vix": 18, ...}}
    """
    try:
        result = explain_prediction(req["ticker"], req["features"])
        return result
    except Exception as e:
        logger.exception("Explain failed")
        raise HTTPException(status_code=500, detail=str(e))

from db.models import SessionLocal
from db.crud import get_accuracy_stats

@app.get("/accuracy/stats", tags=["ML Engine"])
async def accuracy_endpoint(days: int = 30):
    """
    Get prediction accuracy statistics for the dashboard.
    """
    db = SessionLocal()
    try:
        stats = get_accuracy_stats(db, days)
        return stats
    except Exception as e:
        logger.exception("Failed to get accuracy stats")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

from agent.ml.confidence_calibrator import calibrate_confidence

@app.get("/calibration/today", tags=["ML Engine"])
async def calibration_endpoint(vix: float = 14.5, dow_pct: float = 0.5, sgx_pct: float = 0.2):
    """
    Get today's macro confidence calibration.
    Accepts query parameters for VIX, DOW %, and SGX % to simulate current conditions.
    """
    try:
        # In a real scenario, these would be fetched dynamically by the scheduler.
        # We allow them as query params here for easy testing from the UI.
        events = [] # Placeholder for fetched events
        pcr = 1.0 # Placeholder for put-call ratio
        
        result = calibrate_confidence(vix, events, dow_pct, sgx_pct, pcr)
        return result
    except Exception as e:
        logger.exception("Calibration failed")
        raise HTTPException(status_code=500, detail=str(e))

# ── Startup Event ────────────────────────────────────────────────────────────


@app.on_event("startup")
async def startup_event():
    """Log startup information and validate configuration."""
    logger.info("=" * 60)
    logger.info("  %s v1.0.0 starting up", settings.APP_NAME)
    logger.info("  Model: %s", settings.OPENROUTER_MODEL)
    logger.info("  Debug: %s", settings.DEBUG)
    logger.info("=" * 60)

    # Validate that required API keys are set (not just empty strings)
    if not settings.OPENROUTER_API_KEY or settings.OPENROUTER_API_KEY == "your_openrouter_key_here":
        logger.warning("⚠ OPENROUTER_API_KEY is not set or is a placeholder!")
    if not settings.ALPHA_VANTAGE_KEY or settings.ALPHA_VANTAGE_KEY == "your_alpha_vantage_key_here":
        logger.warning("⚠ ALPHA_VANTAGE_KEY is not set or is a placeholder!")
