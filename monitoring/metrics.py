"""
metrics.py — Prometheus Metrics Definitions

Defines application-wide Prometheus metrics for monitoring:
- agent_requests_total: Counter for total agent analysis requests
- agent_latency_seconds: Histogram for agent execution time
- tool_calls_total: Counter for total tool invocations
- tool_retries_total: Counter for tool retry attempts
- pending_reviews_gauge: Gauge for currently pending human reviews
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

try:
    from prometheus_client import Counter, Histogram, Gauge

    agent_requests_total = Counter(
        "agent_requests_total",
        "Total number of agent analysis requests",
        ["endpoint", "status"],
    )

    agent_latency_seconds = Histogram(
        "agent_latency_seconds",
        "Agent execution latency in seconds",
        ["endpoint"],
        buckets=[0.5, 1, 2, 5, 10, 30, 60, 120, 300],
    )

    tool_calls_total = Counter(
        "tool_calls_total",
        "Total number of tool invocations",
        ["tool_name", "status"],
    )

    tool_retries_total = Counter(
        "tool_retries_total",
        "Total number of tool retry attempts",
        ["tool_name"],
    )

    pending_reviews_gauge = Gauge(
        "pending_reviews_gauge",
        "Number of analyses currently pending human review",
    )

    METRICS_AVAILABLE = True
    logger.info("Prometheus metrics initialized")

except ImportError:
    # Graceful fallback if prometheus_client is not installed
    class _NoOp:
        def labels(self, *a, **kw): return self
        def inc(self, *a, **kw): pass
        def dec(self, *a, **kw): pass
        def set(self, *a, **kw): pass
        def observe(self, *a, **kw): pass
        def time(self): 
            from contextlib import contextmanager
            @contextmanager
            def _noop_cm():
                yield
            return _noop_cm()

    agent_requests_total = _NoOp()
    agent_latency_seconds = _NoOp()
    tool_calls_total = _NoOp()
    tool_retries_total = _NoOp()
    pending_reviews_gauge = _NoOp()
    METRICS_AVAILABLE = False
    logger.info("prometheus_client not installed — metrics disabled")
