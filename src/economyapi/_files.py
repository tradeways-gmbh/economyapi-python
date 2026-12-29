"""Files the API answers as their publisher issued them."""

from __future__ import annotations

import re
from collections.abc import Mapping

from pydantic import Field

from ._model import Model

NAME = re.compile(r'filename="([^"/\\]+)"')
TAG = re.compile(r'^(?:W/)?"([0-9a-f]{64})"$')


class Binary(Model):
    """A binary response without a publisher's file name or digest."""

    headers: dict[str, str]
    content: bytes = Field(repr=False)


class File(Model):
    """A publisher's own file: ``Path(file.name).write_bytes(file.content)`` saves it."""

    name: str
    """A name for it, such as ``bls-cpi-2026-10-14-v1.pdf``."""
    media_type: str
    """What it is, such as ``application/pdf`` or ``text/html; charset=utf-8``."""
    content: bytes = Field(repr=False)
    content_hash: str
    """SHA-256 of ``content`` from the response's ETag."""


def described(headers: Mapping[str, str]) -> dict[str, str]:
    """What the headers of an answer say of its file; a field they do not state is missing."""
    name = NAME.search(headers.get("content-disposition", ""))
    tag = TAG.match(headers.get("etag", ""))
    said = {
        "name": name and name[1],
        "media_type": headers.get("content-type"),
        "content_hash": tag and tag[1],
    }
    return {field: value for field, value in said.items() if value}
