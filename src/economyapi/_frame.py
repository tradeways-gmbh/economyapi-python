"""Rows as a pandas data frame. Imported only when a data frame is asked for."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import date, datetime
from decimal import Decimal
from types import UnionType
from typing import Annotated, Any, Union, get_args, get_origin

from ._model import Model

try:
    import pandas as pd
except ImportError as error:
    raise ImportError("Data frames need pandas: pip install 'economyapi[pandas]'") from error


def to_frame(rows: Sequence[Model], item: type[Model], *, decimals: bool) -> pd.DataFrame:
    columns: dict[str, pd.Series[Any]] = {}
    for column, values, kind in _columns(item, rows):
        columns[column] = _column(values, kind, decimals)
    return pd.DataFrame(columns)


def _columns(item: type[Model], rows: Sequence[Any]) -> Iterator[tuple[str, list[Any], object]]:
    """Every leaf field with its values, one per row, and its type.

    A nested resource's fields stand under its name, those of a mapping under their key too. A row
    is None where the resource it would be is missing.
    """
    for name, field in item.model_fields.items():
        # A field only `include` adds makes no column unless a row has it.
        if not field.is_required() and not any(
            row is not None and name in row.model_fields_set for row in rows
        ):
            continue
        # What differs from row to row makes none either: the data of updates of several kinds.
        if field.annotation is Any:
            continue
        column = field.alias or name
        values = [None if row is None else getattr(row, name) for row in rows]
        yield from _leaves(column, values, _plain_type(field.annotation))


def _leaves(
    column: str, values: list[Any], kind: object
) -> Iterator[tuple[str, list[Any], object]]:
    if isinstance(kind, type) and issubclass(kind, Model):
        for name, inner, leaf in _columns(kind, values):
            yield f"{column}.{name}", inner, leaf
    elif get_origin(kind) is dict:
        # Every key any row has, in the order they first appear.
        for key in dict.fromkeys(key for value in values for key in value or ()):
            inner = [None if value is None else value.get(key) for value in values]
            yield from _leaves(f"{column}.{key}", inner, _plain_type(get_args(kind)[1]))
    else:
        yield column, values, kind


def _plain_type(annotation: object) -> object:
    if get_origin(annotation) in (Union, UnionType):
        kinds = [kind for kind in get_args(annotation) if kind is not type(None)]
        if len(kinds) == 1:
            annotation = kinds[0]
    return get_args(annotation)[0] if get_origin(annotation) is Annotated else annotation


def _column(values: list[Any], kind: object, decimals: bool) -> pd.Series[Any]:
    if kind is Decimal and not decimals:
        return pd.Series([None if v is None else float(v) for v in values], dtype="float64")
    if kind is datetime:
        return pd.Series(values, dtype="datetime64[us, UTC]")
    if kind is date:
        return pd.Series(values, dtype="datetime64[us]")
    if kind is int:
        return pd.Series(values, dtype="Int64")
    if get_origin(kind) is list:
        return pd.Series([_plain(value) for value in values], dtype="object")
    return pd.Series(values, dtype="object" if kind is Decimal or not values else None)


def _plain(value: Any) -> Any:
    if isinstance(value, list):
        return [_plain(part) for part in value]
    return value.model_dump() if isinstance(value, Model) else value
