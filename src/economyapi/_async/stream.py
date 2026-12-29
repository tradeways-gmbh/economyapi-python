"""Keeps a stream of events open: connects again whenever the connection ends."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Callable
from typing import Any

import httpx

from .._events import Event, EventReader
from .._http import async_sleep, backoff
from .._read import Query, Read
from .transport import AsyncTransport


async def events_of(
    transport: AsyncTransport,
    read: Read[Any],
    query: Query,
    last_id: Callable[[], str | None],
    *,
    again: bool = False,
) -> AsyncGenerator[tuple[Event, httpx.Response]]:
    """Every event of ``read`` with the response it came in, one connection after the other.

    The first connection is tried as often as the client's ``max_retries`` says, each later one
    without end; with ``again`` the first one is a later one too. A refusal is raised. The caller
    closes the generator, and with it the connection.
    """
    connected, attempt = again, 0
    if again:
        await async_sleep(backoff(attempt))
    while True:
        response = await transport.connect(
            read, query, last_id() if connected else None, without_end=connected
        )
        connected = True
        events = EventReader()
        try:
            async for chunk in response.aiter_bytes():
                for event in events.feed(chunk):
                    if event is None or event.name != "ready":
                        attempt = 0
                    if event is not None:
                        yield event, response
        except httpx.RequestError:
            pass  # The connection broke or fell silent.
        finally:
            await response.aclose()
        # Short after a connection that carried anything, longer after each one that did not.
        await async_sleep(backoff(attempt))
        attempt += 1
