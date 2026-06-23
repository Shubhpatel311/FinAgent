"""
websocket_feed.py — WebSocket Live Price Feed

Provides:
- WebSocketManager: manages multiple WebSocket connections (connect/disconnect/broadcast).
- background_price_feed: polls yfinance every 5s and broadcasts live price updates.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Manages WebSocket connections for live price broadcasting.

    Attributes:
        active_connections: Set of currently connected WebSocket clients.
    """

    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        """Accept and track a new WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info("WebSocket connected — total: %d", len(self.active_connections))

    def disconnect(self, websocket: WebSocket):
        """Remove a disconnected WebSocket."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info("WebSocket disconnected — total: %d", len(self.active_connections))

    async def broadcast(self, message: dict[str, Any]):
        """Send a JSON message to all connected clients."""
        dead = []
        data = json.dumps(message)
        for ws in self.active_connections:
            try:
                await ws.send_text(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


async def background_price_feed(
    manager: WebSocketManager,
    tickers: list[str],
    interval: float = 5.0,
):
    """
    Background task that fetches live prices from yfinance every `interval`
    seconds and broadcasts updates to all connected WebSocket clients.

    Args:
        manager: WebSocketManager instance to broadcast through.
        tickers: List of ticker symbols to track.
        interval: Polling interval in seconds (default 5s).
    """
    import yfinance as yf

    logger.info("Starting price feed for tickers: %s", tickers)

    # Cache previous prices for calculating change
    prev_prices: dict[str, float] = {}

    while manager.active_connections:
        for ticker in tickers:
            try:
                stock = yf.Ticker(ticker)
                # Use fast_info for speed, fall back to history
                try:
                    price = stock.fast_info.get("lastPrice", None)
                except Exception:
                    price = None

                if price is None:
                    hist = stock.history(period="1d")
                    if not hist.empty:
                        price = float(hist["Close"].iloc[-1])

                if price is not None:
                    prev = prev_prices.get(ticker, price)
                    change_pct = ((price - prev) / prev * 100) if prev else 0.0
                    prev_prices[ticker] = price

                    await manager.broadcast({
                        "type": "price_update",
                        "ticker": ticker.upper(),
                        "price": round(price, 4),
                        "change_pct": round(change_pct, 4),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })

            except Exception as e:
                logger.warning("Price feed error for %s: %s", ticker, e)

        await asyncio.sleep(interval)

    logger.info("Price feed stopped — no more connections")
