"""How the arguments of a call become requests: ids, dates, instants and ranges."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Generic, Literal, TypeAlias
from urllib.parse import quote

from ._model import T_co, write_instant

AsOf: TypeAlias = datetime | str
"""An instant: a ``datetime`` with a time zone, or a string such as ``2026-12-01T13:30:00Z``."""
Day: TypeAlias = date | str
"""A date, or a string such as ``2026-12-01``."""
Many: TypeAlias = str | Iterable[str]
"""One value, or several."""


@dataclass(frozen=True)
class Range:
    """The longest ``from``-to-``to`` range one request may ask for."""

    days: float
    unit: Literal["date", "instant"]
    """Dates are inclusive on both ends, instants leave ``to`` out."""
    newest_first: bool = False
    days_ahead: int = 0
    """Without ``to``, the range ends this many days after the instant the answer describes."""


@dataclass(frozen=True)
class Read(Generic[T_co]):
    """One read of the API, as its OpenAPI document states it."""

    path: str
    item: type[T_co]
    max_page: int | None = None
    """The largest page of a list; None for a single resource."""
    range: Range | None = None
    live: bool = False
    """Whether it has no past, so that ``as_of`` cannot apply."""


Query: TypeAlias = dict[str, str]


def url_path(template: str, *ids: str) -> str:
    """The path with its segments filled in.

    An id with a slash is several of them, unless there is one segment for each id.
    """
    names = re.findall(r"\{(\w+)\}", template)
    whole = len(ids) == len(names)
    parts = [part for value in ids for part in ([value] if whole else value.split("/"))]
    if len(parts) != len(names) or any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"{'/'.join(ids)!r} is no id of the form {'/'.join(names)}")
    segments = iter(parts)
    return re.sub(r"\{\w+\}", lambda _: quote(next(segments), safe=""), template)


def instant(value: AsOf, name: str) -> str:
    """The instant as the API reads it, checked to have a time zone."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{name}: expected a time such as 2026-12-01T13:30:00Z") from None
    if value.utcoffset() is None:
        raise ValueError(f"{name}: a time needs its time zone, such as 2026-12-01T13:30:00Z")
    return write_instant(value)


def day(value: Day, name: str) -> str:
    if isinstance(value, str):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            raise ValueError(f"{name}: expected a date such as 2026-12-01") from None
    return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()


def to_query(read: Read[Any], args: Mapping[str, object]) -> Query:
    """The query of a call by the API's names; Python's are ``from_``, ``class_``, ``page_size``."""
    query: Query = {}
    for argument, value in args.items():
        if value is None:
            continue
        name = {"from_": "from", "class_": "class", "page_size": "limit"}.get(argument, argument)
        if (
            name in ("as_of", "expires_at")
            # A read without a range takes ``from`` as the instant to enter its log at.
            or (name in ("from", "to") and (read.range is None or _by_instant(read.range)))
        ):
            query[name] = instant(value, argument)  # type: ignore[arg-type]
        elif name in ("from", "to") or isinstance(value, date):
            query[name] = day(value, argument)  # type: ignore[arg-type]
        elif isinstance(value, bool):
            query[name] = str(value).lower()
        elif isinstance(value, Iterable) and not isinstance(value, str):
            query[name] = ",".join(str(part) for part in value)
        else:
            query[name] = str(value)
    return query


def _by_instant(limits: Range) -> bool:
    return limits.unit == "instant"


def windows(limits: Range | None, query: Query, now: datetime) -> Iterator[Query]:
    """The query split into ranges the read accepts, in the order of the read's rows.

    A query within one range, or without ``from``, goes out as it is. ``to`` is by default what the
    API takes it to be: the instant the answer describes, or the read's days ahead of it.
    """
    if limits is None or "from" not in query:
        yield query
        return
    start = datetime.fromisoformat(query["from"]).replace(tzinfo=UTC)
    if "to" in query:
        end = datetime.fromisoformat(query["to"]).replace(tzinfo=UTC)
    else:
        end = datetime.fromisoformat(query["as_of"]) if "as_of" in query else now
        end += timedelta(days=limits.days_ahead)
        if not _by_instant(limits):
            end = end.replace(hour=0, minute=0, second=0, microsecond=0)
    longest = timedelta(days=limits.days)
    if end - start <= longest:
        yield query
        return
    step = timedelta(0) if _by_instant(limits) else timedelta(days=1)
    ranges = []
    while start <= end if step else start < end:
        stop = min(start + longest, end)
        ranges.append((start, stop))
        start = stop + step
    write: Callable[[datetime, str], str] = instant if _by_instant(limits) else day
    for first, last in reversed(ranges) if limits.newest_first else ranges:
        yield {**query, "from": write(first, "from_"), "to": write(last, "to")}
