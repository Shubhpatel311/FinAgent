"""
retry.py — Resilience Layer

Provides:
- DataUnavailableError: Custom exception for tool-level data retrieval failures.
- fetch_with_retry(): A tenacity-powered wrapper that retries HTTP calls with
  exponential backoff (3 attempts, 2–10 s waits) and returns a safe error dict
  on final failure.
- prompt_adjuster(): Generates a dynamic system-prompt suffix that warns the
  LLM about missing data so it reports gaps instead of guessing.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)


# ── Custom Exception ──────────────────────────────────────────────────────────


class DataUnavailableError(Exception):
    """
    Raised when a financial data tool fails to retrieve the requested data
    after all retry attempts or when the upstream API returns no usable data.
    """

    def __init__(self, source: str, detail: str) -> None:
        self.source = source
        self.detail = detail
        super().__init__(f"[{source}] {detail}")


# ── Retry Decorator ──────────────────────────────────────────────────────────


def fetch_with_retry(
    func: Callable[..., Any],
    *args: Any,
    **kwargs: Any,
) -> dict[str, Any]:
    """
    Execute *func* with exponential-backoff retry logic.

    Retry policy:
    - Up to 3 attempts.
    - Exponential wait: multiplier=1, min=2 s, max=10 s.
    - Retries only on `requests.exceptions.RequestException` and
      `DataUnavailableError`.

    On final failure, instead of propagating the exception this function
    returns a safe error dict so the agent can keep running with degraded
    confidence.

    Returns:
        On success: whatever *func* returns (expected to be a dict).
        On final failure: {"error": True, "message": str, "data": None}
    """
    import requests

    tool_name = func.__name__

    def _log_retry(retry_state):
        logger.warning(
            "Retrying %s (attempt %d/3) after error: %s",
            tool_name, retry_state.attempt_number,
            retry_state.outcome.exception()
        )
        tool_retries_total.labels(tool_name=tool_name).inc()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(
            (requests.exceptions.RequestException, DataUnavailableError)
        ),
        before_sleep=_log_retry,
        reraise=True,
    )
    def _inner() -> Any:
        return func(*args, **kwargs)

    try:
        result = _inner()
        tool_calls_total.labels(tool_name=tool_name, status="success").inc()
        return result
    except Exception as exc:
        tool_calls_total.labels(tool_name=tool_name, status="error").inc()
        logger.error("All retry attempts exhausted for %s: %s", tool_name, exc)
        return {"error": True, "message": str(exc), "data": None}



# ── Prompt Adjuster ───────────────────────────────────────────────────────────


def prompt_adjuster(context: dict[str, Any]) -> str:
    """
    Generate a dynamic system-prompt suffix that warns the LLM about data gaps.

    Called by the orchestrator when any tool returned an error dict.
    The suffix instructs the LLM to:
    1. Acknowledge each missing data point by name.
    2. Never substitute made-up figures.
    3. Explicitly mark the report confidence as degraded.

    Args:
        context: A dict mapping tool names to their return values.
                 Entries with ``error=True`` are treated as failures.

    Returns:
        A string to append to the system prompt.
    """
    failed_tools: list[str] = []
    for tool_name, result in context.items():
        if isinstance(result, dict) and result.get("error"):
            failed_tools.append(
                f"- Tool '{tool_name}' failed: {result.get('message', 'unknown error')}"
            )

    if not failed_tools:
        return ""

    failures_block = "\n".join(failed_tools)
    return (
        "\n\n--- DATA GAP NOTICE ---\n"
        "The following tools failed to return data:\n"
        f"{failures_block}\n\n"
        "IMPORTANT INSTRUCTIONS:\n"
        "1. Do NOT fabricate or estimate any figures for the missing data.\n"
        "2. Explicitly state in your analysis that this data is unavailable.\n"
        "3. Add each missing data point to the risk_flags list.\n"
        "4. Set the confidence field to 'low'.\n"
        "--- END NOTICE ---"
    )
