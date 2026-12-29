"""What a request carries and what an answer means, without sending anything."""

from __future__ import annotations

import asyncio
import json
import os
import random
import re
import time
from importlib.metadata import version

import httpx

from ._errors import BY_CODE, ApiError

BASE_URL = "https://api.economyapi.com/v2"
KEY_VARIABLE = "ECONOMYAPI_API_KEY"
LONGEST_WAIT = 60.0
"""A wait the API asks for beyond this many seconds is the caller's to decide."""


def resolve_key(given: str | None) -> str:
    key = (given if given is not None else os.environ.get(KEY_VARIABLE, "")).strip()
    if not key:
        raise ValueError(f"No API key: pass api_key or set {KEY_VARIABLE}")
    # The HTTP library would quote an illegal header value, and with it the key, in its error.
    if not re.fullmatch(r"[\x21-\x7e]+", key):
        raise ValueError("The API key contains characters no key has")
    return key


def headers(key: str) -> dict[str, str]:
    return {
        "accept": "application/json",
        "authorization": f"Bearer {key}",
        "user-agent": f"economyapi-python/{version('economyapi')}",
    }


def error_of(response: httpx.Response) -> ApiError:
    """The exception for an answer that is no success."""
    status = response.status_code
    retry_after = _seconds(response.headers.get("retry-after"))
    request_id = response.headers.get("economyapi-request-id")
    try:
        error = json.loads(response.content)["error"]
        code, message = str(error["code"]), str(error["message"])
        param, request_id = error.get("param"), error.get("request_id") or request_id
    except (ValueError, KeyError, TypeError, AttributeError):
        # Not the API's own answer: something between it and the caller.
        code = (
            "rate_limited" if status == 429 else "internal" if status >= 500 else "invalid_response"
        )
        message, param = f"HTTP {status} without an error of the API", None
    return BY_CODE.get(code, ApiError)(
        code,
        message,
        status=status,
        param=param,
        request_id=request_id,
        retry_after=retry_after,
        headers=response.headers,
    )


def wait_before_retry(response: httpx.Response | None, attempt: int) -> float | None:
    """Seconds before the next attempt; None when another one is no use.

    ``response`` is None after a connection error. A used-up daily limit starts again at 00:00 UTC,
    so it is never waited for, however close midnight is.
    """
    wait = backoff(attempt)
    if response is None:
        return wait
    status = response.status_code
    if status != 429 and status < 500:
        return None
    if status == 429 and response.headers.get("ratelimit-remaining") == "0":
        return None
    asked = _seconds(response.headers.get("retry-after"))
    if asked is None:
        return wait
    return max(asked, wait) if asked <= LONGEST_WAIT else None


def _seconds(value: str | None) -> float | None:
    return float(value) if value is not None and re.fullmatch(r"\d{1,9}", value) else None


def sleep(seconds: float) -> None:
    time.sleep(seconds)


def backoff(attempt: int) -> float:
    """Seconds before the next attempt, longer after each one and never the same for two clients."""
    return float(min(2**attempt, 30)) * random.uniform(0.5, 1.0)


async def async_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)
