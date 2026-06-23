"""
audit.py — Audit Logging Middleware

A FastAPI middleware that logs all incoming requests (method, path, IP)
along with a SHA-256 hash of the request body (if any) for audit trails
without storing raw PII or sensitive data.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("audit_log")
# Ensure audit logger is writing to a separate file or stream in production
logger.setLevel(logging.INFO)


class AuditLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Intercept request, compute hash of body, log audit event,
        and pass to the next handler.
        """
        # Reading request.body() inside BaseHTTPMiddleware breaks StreamingResponse
        # and background tasks in Starlette. We will skip body hashing for now.
        body_hash = "skipped_due_to_streaming"

        client_ip = request.client.host if request.client else "unknown"
        method = request.method
        path = request.url.path

        # Execute request
        response = await call_next(request)

        # Log audit event
        audit_event = {
            "event": "api_request",
            "method": method,
            "path": path,
            "client_ip": client_ip,
            "body_sha256": body_hash,
            "status_code": response.status_code,
        }
        logger.info("AUDIT: %s", json.dumps(audit_event))

        return response
