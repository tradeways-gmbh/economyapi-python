"""Reads Server-Sent Events from the bytes of a connection, however they are cut."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Event:
    name: str = "message"
    id: str | None = None
    lines: list[bytes] = field(default_factory=list)

    @property
    def data(self) -> bytes:
        return b"\n".join(self.lines)


class EventReader:
    """Takes the bytes in order; an event the connection broke off in never comes out."""

    def __init__(self) -> None:
        self._rest = b""
        self._event = Event()

    def feed(self, chunk: bytes) -> list[Event | None]:
        """The events that ended in ``chunk``; None for a comment, the sign of life of a stream."""
        found: list[Event | None] = []
        # Only at line feeds: `str.splitlines` would also cut at separators inside a headline.
        *lines, self._rest = (self._rest + chunk).split(b"\n")
        for line in lines:
            line = line.removesuffix(b"\r")
            if not line:
                if self._event.lines:
                    found.append(self._event)
                self._event = Event()
            elif line.startswith(b":"):
                found.append(None)
            else:
                name, _, value = line.partition(b":")
                value = value.removeprefix(b" ")
                if name == b"data":
                    self._event.lines.append(value)
                elif name == b"event":
                    self._event.name = value.decode()
                elif name == b"id":
                    self._event.id = value.decode()
        return found
