"""Follows what changes: the log of updates, its live stream, and series kept current by it."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from .._errors import ForbiddenError
from .._model import Kind, Model, Page, T_co
from .._read import AsOf, Day, Many, Read, day
from .stream import events_of
from .transport import AsyncTransport, parse

if TYPE_CHECKING:
    import pandas as pd

U_co = TypeVar("U_co", bound=Kind, covariant=True)


class AsyncUpdateLog(Generic[U_co]):
    """The updates after ``cursor``, or from the instant ``from_`` on, oldest first, until none is
    left.

    ``cursor`` is the position behind the last update you received, and once the iteration ended,
    behind everything it looked at. Store it when you are done with an update, and pass it as
    ``cursor`` to continue there. Iterating again reads what has come since.
    """

    def __init__(
        self, transport: AsyncTransport, read: Read[U_co], cursor: str | None, **args: object
    ) -> None:
        self.cursor = cursor
        self._transport = transport
        self._query = {"limit": str(read.max_page), **transport.query(read, args)}
        # Of one kind alone, the class of a row and the columns of a data frame are known.
        self._read = replace(read, item=read.item.of_kind(self._query.get("kind", "")))

    async def __aiter__(self) -> AsyncIterator[U_co]:
        async for page in self._pages():
            for update in page.data:
                self.cursor = update.id
                yield update
            self.cursor = page.meta.next_cursor

    async def pages(self) -> AsyncIterator[Page[U_co]]:
        """The pages that hold updates; ``cursor`` is then the position behind the page."""
        async for page in self._pages():
            self.cursor = page.meta.next_cursor
            if page.data:
                yield page

    async def _pages(self) -> AsyncIterator[Page[U_co]]:
        cursor = self.cursor
        # ``from`` says where to enter the log; a position replaces it.
        entered = {name: value for name, value in self._query.items() if name != "from"}
        while True:
            query = self._query if cursor is None else {**entered, "cursor": cursor}
            page = await self._transport.page(self._read, self._read.path, query)
            yield page
            if not page.data:
                return
            cursor = page.meta.next_cursor

    async def to_df(self, *, decimals: bool = False) -> pd.DataFrame:
        """One row per update (``pip install 'economyapi[pandas]'``).

        With a single ``kind``, the fields of its ``data`` are columns such as
        ``data.figure.actual.value``; else the frame has the columns all kinds share. See
        ``Pager.to_df`` for the types.
        """
        from .._frame import to_frame

        return to_frame([row async for row in self], self._read.item, decimals=decimals)


class AsyncUpdateStream(Generic[U_co]):
    """Updates as they enter the log, over a connection that is opened again whenever it ends.

    ``cursor`` is the position behind the last update you received. Store it when you are done with
    an update, and pass it as ``cursor`` to continue there. Iterating again continues too, also
    after an error.

    A stream that has stood is connected again without end; the first connection is tried as often
    as the client's ``max_retries`` says. A refusal is raised, on every connection: the key or the
    account no longer reads this, or, as ``RateLimitedError``, the account made its requests for
    today or holds as many open streams as it may.
    """

    def __init__(
        self, transport: AsyncTransport, read: Read[U_co], cursor: str | None, **args: object
    ) -> None:
        self.cursor = cursor
        self._transport = transport
        self._read = read
        self._query = transport.query(self._read, args)

    async def __aiter__(self) -> AsyncIterator[U_co]:
        query = self._query if self.cursor is None else {**self._query, "cursor": self.cursor}
        events = events_of(self._transport, self._read, query, lambda: self.cursor)
        try:
            async for event, response in events:
                if event.name == "ready":
                    self.cursor = self.cursor or event.id
                    continue
                update = parse(self._read.item, event.data, response)
                # An update can come again after a reconnect; positions only rise.
                if self.cursor is None or int(update.id) > int(self.cursor):
                    self.cursor = update.id
                    yield update
        finally:
            await events.aclose()


class AsyncSeriesFollower(Generic[T_co]):
    """The values of some series, and from then on what is added to them or revised.

    Without ``cursor`` it loads the series and then reads what changed meanwhile; with one it only
    reads what changed since. ``cursor`` is None until the load is complete, and then the position
    behind the last change whose rows you all received: store it with the rows, and pass it as
    ``cursor`` next time. Iterating again reads what has changed since.

    A row can come twice, such as after you stopped halfway. Rows are the same by ``series_id`` and
    ``period``, and with ``versions`` also ``known_at``; the later one counts.
    """

    def __init__(
        self,
        transport: AsyncTransport,
        log: Read[Kind],
        observations: Read[T_co],
        history: Read[Model],
        series: Many,
        *,
        versions: bool,
        cursor: str | None,
        from_: Day | None,
        as_of: AsOf | None,
    ) -> None:
        self.cursor = cursor
        self._transport = transport
        self._updates = log
        self._observations = observations
        self._history = history
        self._series = [series] if isinstance(series, str) else list(series)
        self._versions = versions
        self._from = None if from_ is None else date.fromisoformat(day(from_, "from_"))
        self._as_of = as_of

    async def __aiter__(self) -> AsyncIterator[T_co]:
        if self.cursor is None:
            # The position first: what changes during the load is then not missed.
            start = self._log(page_size=1)
            async for _ in start.pages():
                break
            async for row in self._load(self._series, self._from):
                yield row
            self.cursor = start.cursor
        log = self._log()
        async for update in log:
            if update.kind == "observation":
                async for row in self._changed(update.data):
                    yield row
            self.cursor = update.id
        self.cursor = log.cursor

    def _log(self, page_size: int | None = None) -> AsyncUpdateLog[Kind]:
        return AsyncUpdateLog(
            self._transport,
            self._updates,
            self.cursor,
            kind="observation",
            series=self._series,
            as_of=self._as_of,
            page_size=page_size,
        )

    async def _load(
        self, series: list[str], first: date | None, last: date | None = None
    ) -> AsyncIterator[T_co]:
        if not self._versions:
            async for row in self._transport.rows(
                self._observations, series=series, from_=first, to=last, as_of=self._as_of
            ):
                yield row
            return
        for id in series:
            async for version in self._transport.rows(
                self._history, id, from_=first, to=last, as_of=self._as_of
            ):
                yield self._of(id, version)

    def _of(self, series_id: str, row: Model) -> T_co:
        fields = {name: getattr(row, name) for name in row.model_fields_set}
        return self._observations.item.model_validate({**fields, "series_id": series_id})

    async def _changed(self, change: Any) -> AsyncIterator[T_co]:
        """The changed values, oldest first."""
        listed = sorted(change.observations, key=lambda row: row.period)
        if change.changed_count > len(listed):
            # The update lists the newest ones; the series itself has the rest.
            first = max(change.changed_from, self._from or change.changed_from)
            last = listed[0].period - timedelta(days=1)
            if first <= last:
                try:
                    async for row in self._load([change.series_id], first, last):
                        yield row
                except ForbiddenError:
                    # It changed before the first period this key reads: start there.
                    async for row in self._load([change.series_id], None, last):
                        yield row
        for changed in listed:
            if self._from is None or changed.period >= self._from:
                yield self._of(change.series_id, changed)

    async def to_df(self, *, decimals: bool = False) -> pd.DataFrame:
        """All rows as a pandas data frame; see ``Pager.to_df``."""
        from .._frame import to_frame

        return to_frame([row async for row in self], self._observations.item, decimals=decimals)
