"""The base of every generated model and the envelope of every answer."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    ClassVar,
    Generic,
    Self,
    TypeAlias,
    TypeVar,
    cast,
    get_args,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    ModelWrapValidatorHandler,
    PlainSerializer,
    model_validator,
)

if TYPE_CHECKING:
    import pandas as pd


def write_instant(moment: datetime) -> str:
    """UTC to the millisecond, rounded down: the form the API reads and writes."""
    utc = moment.astimezone(UTC)
    return f"{utc:%Y-%m-%dT%H:%M:%S}.{utc.microsecond // 1000:03d}Z"


Instant: TypeAlias = Annotated[datetime, PlainSerializer(write_instant, when_used="json")]


class Model(BaseModel):
    """One resource of the API. Fields this release does not know are ignored.

    A field whose name is a Python keyword has an underscore behind it (``from_``) and keeps the
    API's name in ``model_dump`` and data frames.
    """

    model_config = ConfigDict(
        frozen=True, extra="ignore", protected_namespaces=(), serialize_by_alias=True
    )


class Kind(Model):
    """A resource whose ``kind`` decides what its ``data`` holds.

    Each kind this release knows is a subclass. One it does not know stays the resource itself,
    with ``data`` as the API sent it.
    """

    # The concrete model declares these fields in wire order, also used by data frames.
    if TYPE_CHECKING:
        id: str
        kind: str
        data: Any

    _kinds: ClassVar[dict[str, type[Kind]]]

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        if Kind in cls.__bases__:
            cls._kinds = {}
        else:
            [name] = get_args(cls.model_fields["kind"].annotation)
            cls._kinds[name] = cls

    @classmethod
    def of_kind(cls, name: str) -> type[Self]:
        """The class of a kind, or the resource itself for one this release does not know."""
        return cast("type[Self]", cls._kinds.get(name, cls))

    @model_validator(mode="wrap")
    @classmethod
    def _as_its_kind(cls, value: Any, validate: ModelWrapValidatorHandler[Kind]) -> Kind:
        if Kind in cls.__bases__ and isinstance(value, dict):
            own = cls.of_kind(str(value.get("kind")))
            if own is not cls:
                return own.model_validate(value)
        return validate(value)


T = TypeVar("T", bound=Model)
T_co = TypeVar("T_co", bound=Model, covariant=True)


class Gap(Model):
    start_date: date
    end_date: date


class Coverage(Model):
    """What is held of the data a read answers from."""

    first_period: date | None
    """The first period or day held; None where nothing is."""
    point_in_time_from: Instant | None
    """The instant from which the data is known: as of an earlier one there is none."""
    gaps: list[Gap] | None
    """Stretches in between that are not held, both ends included; None where they are not known."""


class LeftOut(Model):
    what: str
    parameter: str
    value: str


class Meta(Model):
    as_of: Instant
    """The instant the answer describes."""


class PageMeta(Meta):
    next_cursor: str | None
    """Where the next page starts; None on the last one."""
    coverage: Coverage | None = None
    """What is held of the data, where the request reaches before it or into a gap; None where the
    answer is whole and for lists that state none."""
    left_out: list[LeftOut] | None = None
    """What a default left out of the answer, each with the parameter that includes it. None for
    lists whose defaults leave nothing out."""
    panel_measures: list[dict[str, str]] | None = None
    """For the entities of a panel, what it states of each: ``measure_id``, ``name`` and ``unit``.
    None for other lists."""
    panel_coverage: Coverage | None = None
    """For the entities of a panel, what is held of it; None for other lists."""


class One(Model, Generic[T]):
    data: T
    meta: Meta


class Page(Model, Generic[T]):
    """One page of a list, as the API answered it."""

    data: list[T]
    meta: PageMeta

    def to_df(self, *, decimals: bool = False) -> pd.DataFrame:
        """The page's rows as a data frame; see ``Pager.to_df``."""
        from ._frame import to_frame

        # The class is `Page[Item]`: its field says what a row is, also on an empty page.
        item = type(self).model_fields["data"].annotation.__args__[0]  # type: ignore[union-attr]
        return to_frame(self.data, item, decimals=decimals)
