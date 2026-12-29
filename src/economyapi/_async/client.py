"""The client a program creates."""

from __future__ import annotations

from abc import ABC, abstractmethod
from types import TracebackType
from typing import Self

import httpx

from .._http import BASE_URL, resolve_key
from .._read import AsOf
from .transport import AsyncTransport


class AsyncResource:
    def __init__(self, transport: AsyncTransport) -> None:
        self._transport = transport


class AsyncBaseClient(ABC):
    """Economy API's async client.

    ``api_key`` is by default the environment variable ``ECONOMYAPI_API_KEY``. ``as_of`` applies to
    every call that names none of its own. A failed request is repeated up to ``max_retries`` times
    where that can help. ``http_client`` brings your own proxy or TLS settings; you close it.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        as_of: AsOf | None = None,
        base_url: str = BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 5,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        key = resolve_key(api_key)
        self._owns_http = http_client is None
        self._transport = AsyncTransport(
            httpx.AsyncClient(timeout=timeout) if http_client is None else http_client,
            base_url=base_url,
            api_key=key,
            as_of=as_of,
            max_retries=max_retries,
        )
        self._add_reads(self._transport)

    @abstractmethod
    def _add_reads(self, transport: AsyncTransport) -> None: ...

    async def aclose(self) -> None:
        if self._owns_http:
            await self._transport.http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()
