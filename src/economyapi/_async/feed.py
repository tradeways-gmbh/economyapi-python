"""Follows the feed: its newest entries, and from then on what enters, changes or leaves."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from typing import Generic, Protocol, TypeVar, cast

from .._errors import ConnectionFailedError, InternalError
from .._model import Kind, Model
from .._read import Read
from .stream import events_of
from .transport import AsyncTransport, parse

C_co = TypeVar("C_co", bound=Model, covariant=True)


class _Change(Protocol):
    id: str
    status: str


WINDOW = 100
"""How many of the newest entries the API's stream watches."""


def _place(entry: object) -> tuple[object, int]:
    return vars(entry)["captured_at"], int(vars(entry)["id"])


class AsyncFeedStream(Generic[C_co]):
    """The newest 100 entries of the feed, oldest first, and then every change to them.

    Each item is the entry with its ``id`` as it looks now: a new one or one whose rating changed.
    One that left the feed comes once more as it last looked, with the ``status`` ``removed``. The
    connection is opened again whenever it ends; what happened meanwhile then comes first.
    Iterating again goes on from there too.

    A stream that has stood is connected again without end; the first connection is tried as often
    as the client's ``max_retries`` says. A refusal is raised, on every connection: the key or the
    account no longer reads this, or, as ``RateLimitedError``, the account made its requests for
    today or holds as many open streams as it may.
    """

    def __init__(
        self,
        transport: AsyncTransport,
        newest: Read[Kind],
        stream: Read[C_co],
        **args: object,
    ) -> None:
        self._transport = transport
        self._newest = newest
        self._stream = stream
        self._query = transport.query(stream, args)
        self._shown: dict[str, Model] = {}
        self._stood = False

    async def __aiter__(self) -> AsyncIterator[C_co]:
        while True:
            events = events_of(
                self._transport, self._stream, self._query, lambda: None, again=self._stood
            )
            try:
                async for event, response in events:
                    if event.name == "ready":
                        # The stream has no positions: the feed itself says what was missed.
                        page = await self._transport.page(
                            self._newest,
                            self._newest.path,
                            {**self._query, "limit": str(WINDOW)},
                        )
                        self._stood = True
                        changes = self._compared(page.data)
                    else:
                        changes = [parse(self._stream.item, event.data, response)]
                    for change in changes:
                        if self._take(change):
                            yield change
            except (ConnectionFailedError, InternalError):
                if not self._stood:
                    raise
            finally:
                await events.aclose()

    def _compared(self, newest: Iterable[Kind]) -> list[C_co]:
        """What the newest entries say of those shown: the ones that left, then every other."""
        shown = self._shown
        now: dict[str, Model] = {
            entry.id: self._stream.item.model_validate(
                {**entry.model_dump(mode="json", exclude_unset=True), "status": "listed"}
            )
            for entry in newest
        }
        # One before the end of a full page is only too old for it, or was until another left.
        end = min(map(_place, now.values())) if len(now) == WINDOW else None
        shown_end = min(map(_place, shown.values())) if len(shown) == WINDOW else None
        left = [
            entry.model_copy(update={"status": "removed"})
            for id, entry in shown.items()
            if id not in now and (end is None or _place(entry) > end)
        ]
        found = []
        for id, entry in sorted(now.items(), key=lambda item: _place(item[1])):
            if id not in shown and shown_end is not None and _place(entry) < shown_end:
                shown[id] = entry
            else:
                found.append(entry)
        return cast("list[C_co]", left + found)

    def _take(self, change: Model) -> bool:
        """Notes the change; False if it says nothing new."""
        shown, id = self._shown, cast(_Change, change).id
        if cast(_Change, change).status == "removed":
            return shown.pop(id, None) is not None
        if shown.get(id) == change:
            return False
        if len(shown) >= WINDOW and id not in shown:
            oldest = min(shown.values(), key=_place)
            if _place(change) < _place(oldest):
                return False
            del shown[cast(_Change, oldest).id]
        shown[id] = change
        return True
