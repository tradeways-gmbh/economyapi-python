"""Sends a read and pages through a list."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import TYPE_CHECKING, Any, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .._errors import ConnectionFailedError, InvalidResponseError
from .._files import Binary, File, described
from .._http import async_sleep, error_of, headers, wait_before_retry
from .._model import One, Page, T, T_co
from .._read import AsOf, Query, Read, instant, to_query, url_path, windows

if TYPE_CHECKING:
    import pandas as pd

M = TypeVar("M", bound=BaseModel)
SILENCE = 45.0
"""Seconds without a byte after which a stream is dead: the API sends one every 15 at least."""


class AsyncTransport:
    """One connection pool with the key, the retries and the default ``as_of`` of its client."""

    def __init__(
        self,
        http: httpx.AsyncClient,
        *,
        base_url: str,
        api_key: str,
        as_of: AsOf | None,
        max_retries: int,
    ) -> None:
        self.http = http
        self._base_url = base_url.rstrip("/")
        self._headers = headers(api_key)
        self._as_of = None if as_of is None else instant(as_of, "as_of")
        self._max_retries = max_retries

    async def one(self, read: Read[T], *ids: str, **args: object) -> T:
        response = await self.get(url_path(read.path, *ids), self.query(read, args))
        answer: One[T] = parse(One[read.item], response.content, response)  # type: ignore[name-defined]
        return answer.data

    def rows(self, read: Read[T], *ids: str, **args: object) -> AsyncPager[T]:
        return AsyncPager(self, read, url_path(read.path, *ids), self.query(read, args))

    async def page(self, read: Read[T], path: str, query: Query) -> Page[T]:
        response = await self.get(path, query)
        return parse(Page[read.item], response.content, response)  # type: ignore[name-defined]

    async def binary(self, read: Read[Binary], *ids: str, **args: object) -> Binary:
        media = "application/octet-stream"
        response = await self.get(url_path(read.path, *ids), self.query(read, args), accept=media)
        if response.status_code != 204 and not response.headers.get("content-type", "").startswith(
            media
        ):
            raise invalid(response, "expected binary content")
        return Binary(headers=dict(response.headers), content=response.content)

    async def file(self, read: Read[File], *ids: str, **args: object) -> File:
        """A file as its publisher issued it, whole."""
        response = await self.get(url_path(read.path, *ids), self.query(read, args), accept="*/*")
        content = response.content
        try:
            file = File.model_validate({**described(response.headers), "content": content})
        except ValidationError as error:
            raise misfit(response, error) from None
        if sha256(content).hexdigest() != file.content_hash:
            raise invalid(response, "its content is not the one its hash names")
        return file

    async def connect(
        self, read: Read[Any], query: Query, last_id: str | None, *, without_end: bool
    ) -> httpx.Response:
        """An open stream of events that starts after the event ``last_id``; the caller closes it.

        ``without_end`` asks again however often it takes, instead of ``max_retries`` times.
        """
        limits = self.http.timeout
        response = await self._send(
            self.http.build_request(
                "GET",
                f"{self._base_url}{read.path}",
                params=query,
                headers={
                    **self._headers,
                    "accept": "text/event-stream",
                    **({} if last_id is None else {"last-event-id": last_id}),
                },
                timeout=httpx.Timeout(
                    connect=limits.connect, read=SILENCE, write=limits.write, pool=limits.pool
                ),
            ),
            stream=True,
            without_end=without_end,
        )
        media = response.headers.get("content-type", "")
        if media.startswith("text/event-stream"):
            return response
        await response.aclose()
        raise invalid(response, f"it is {media or 'of no type'}, not a stream of events")

    def query(self, read: Read[Any], args: Mapping[str, object]) -> Query:
        query = to_query(read, args)
        if self._as_of is not None:
            if read.live:
                raise ValueError("This read is live only, and this client has an as_of")
            query.setdefault("as_of", self._as_of)
        return query

    async def get(
        self, path: str, query: Query, *, accept: str = "application/json"
    ) -> httpx.Response:
        """The whole answer to one request, whatever it holds."""
        return await self._send(
            self.http.build_request(
                "GET",
                f"{self._base_url}{path}",
                params=query,
                headers={**self._headers, "accept": accept},
            )
        )

    async def _send(
        self, request: httpx.Request, *, stream: bool = False, without_end: bool = False
    ) -> httpx.Response:
        """The answer to a request, asked for again while the API is busy or unreachable."""
        attempt = 0
        while True:
            response, failure = None, None
            try:
                response = await self.http.send(request, stream=stream)
                if response.is_success:
                    return response
                await response.aread()
            except httpx.UnsupportedProtocol:
                raise  # A mistyped base URL: no attempt can succeed.
            except httpx.RequestError as error:
                response, failure = None, error
            again = without_end or attempt < self._max_retries
            if stream and response is not None and response.status_code == 429:
                # The account's day is used up or its open streams are: the caller's to decide.
                again = False
            wait = wait_before_retry(response, attempt) if again else None
            if wait is None:
                if response is not None:
                    raise error_of(response)
                raise ConnectionFailedError(repr(failure)) from failure
            await async_sleep(wait)
            attempt += 1


def parse(model: type[M], content: bytes, response: httpx.Response) -> M:
    """What ``response`` says in ``content``, its whole body or one event of it."""
    try:
        return model.model_validate_json(content)
    except ValidationError as error:
        raise misfit(response, error) from None


def misfit(response: httpx.Response, error: ValidationError) -> InvalidResponseError:
    first = error.errors(include_url=False, include_input=False)[0]
    where = ".".join(str(part) for part in first["loc"])
    return invalid(response, f"{where}: {first['msg']}")


def invalid(response: httpx.Response, why: str) -> InvalidResponseError:
    return InvalidResponseError(
        "invalid_response",
        f"The answer does not have the expected form: {why}",
        status=response.status_code,
        request_id=response.headers.get("economyapi-request-id"),
    )


class AsyncPager(Generic[T_co]):
    """The rows of a list, read page by page while you iterate.

    A range longer than the API answers at once is read in several, all as of one instant. Iterating
    again asks the API again.
    """

    def __init__(
        self, transport: AsyncTransport, read: Read[T_co], path: str, query: Query
    ) -> None:
        self._transport = transport
        self._read = read
        self._path = path
        self._query = query

    async def __aiter__(self) -> AsyncIterator[T_co]:
        async for page in self.pages():
            for row in page.data:
                yield row

    async def pages(self, *, cursor: str | None = None) -> AsyncIterator[Page[T_co]]:
        """The pages themselves, each with ``meta.as_of`` and ``meta.next_cursor``.

        ``cursor`` continues after a page read earlier; pass the arguments that page was read with.
        """
        # Every request counts against the daily limit, so pages are as large as they may be.
        query = {"limit": str(self._read.max_page), **self._query}
        # A cursor belongs to one range, so it is continued as it was issued.
        ranges = [query] if cursor else windows(self._read.range, query, datetime.now(UTC))
        as_of = None
        for window in ranges:
            if as_of is not None:
                window = {**window, "as_of": as_of}
            while True:
                if cursor:
                    window = {**window, "cursor": cursor}
                page = await self._transport.page(self._read, self._path, window)
                yield page
                as_of = as_of or instant(page.meta.as_of, "as_of")
                cursor = page.meta.next_cursor
                if cursor is None:
                    break

    async def to_df(self, *, decimals: bool = False) -> pd.DataFrame:
        """All rows as a pandas data frame (``pip install 'economyapi[pandas]'``).

        Values are ``float64``, or exact ``Decimal`` objects with ``decimals=True``; instants are
        UTC timestamps. The fields of a nested resource are columns such as ``release.name``.
        """
        from .._frame import to_frame

        return to_frame([row async for row in self], self._read.item, decimals=decimals)
