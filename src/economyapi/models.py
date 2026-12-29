# Generated; do not edit.
"""The resources the API answers with."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Literal

from economyapi._model import Instant, Model


class AccountProduct(Model):
    id: str
    name: str
    economies: list[str] | None
    complete: bool


class AccountSample(Model):
    as_of: Instant
    futures_roots: list[str]


class Account(Model):
    tier: Literal["test", "private", "business", "commercial"] | str
    access_until: dt.date | None
    delay_hours: int | None
    daily_limit: int | None
    history_from: dt.date | None
    options_history_from: dt.date | None
    products: list[AccountProduct]
    sample: AccountSample | None


class MissingStretch(Model):
    start_date: dt.date
    end_date: dt.date


class Coverage(Model):
    first_period: dt.date | None
    point_in_time_from: Instant | None
    gaps: list[MissingStretch] | None


class Series(Model):
    id: str
    name: str
    publisher_id: str
    economy: str | None
    topic: (
        Literal[
            "inflation",
            "employment",
            "growth",
            "consumption",
            "industry",
            "housing",
            "trade",
            "energy",
            "surveys",
            "credit",
            "rates",
            "volatility",
            "sentiment",
            "flows",
            "positioning",
            "earnings",
            "forecasts",
        ]
        | str
    )
    impact: Literal["high", "medium", "low"] | str
    unit: str
    frequency: (
        Literal[
            "daily",
            "weekly",
            "monthly",
            "bimonthly",
            "quarterly",
            "fiscal-quarterly",
            "fiscal-semiannual",
            "annual",
            "irregular",
        ]
        | str
    )
    seasonal_adjustment: Literal["sa", "nsa"] | str
    last_period: dt.date | None
    coverage: Coverage


class Observation(Model):
    period: dt.date
    period_end_date: dt.date | None
    value: Decimal | None
    missing_reason: (
        Literal[
            "not_published",
            "withheld",
            "withdrawn",
            "not_applicable",
            "next_count_pending",
            "no_earlier_count",
            "count_missing",
            "nav_missing",
            "split",
            "reversed",
            "contradiction",
            "uncertain",
            "first_date",
            "date_missing",
            "not_held",
        ]
        | str
        | None
    )
    unit: str
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str
    published_at: Instant | None
    captured_at: Instant | None


class CalendarRelease(Model):
    id: str
    name: str
    kind: (
        Literal[
            "release",
            "decision",
            "press-conference",
            "minutes",
            "auction",
            "appearance",
            "earnings",
            "holiday",
            "non-economic",
        ]
        | str
    )
    economy: str
    currency: str
    impact: Literal["high", "medium", "low", "holiday", "non-economic"] | str
    publisher_id: str


class CalendarActual(Model):
    value: Decimal | None
    missing_reason: (
        Literal[
            "not_published",
            "withheld",
            "withdrawn",
            "not_applicable",
            "next_count_pending",
            "no_earlier_count",
            "count_missing",
            "nav_missing",
            "split",
            "reversed",
            "contradiction",
            "uncertain",
            "first_date",
            "date_missing",
            "not_held",
        ]
        | str
        | None
    )
    text: str | None
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str
    published_at: Instant | None
    captured_at: Instant | None


class CalendarForecast(Model):
    source: str
    value: Decimal
    text: str | None
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str
    published_at: Instant | None
    captured_at: Instant | None


class CalendarSurprise(Model):
    value: Decimal
    text: str | None
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str


class CalendarPrevious(Model):
    value: Decimal
    text: str | None
    of: Literal["prior_period", "year_earlier", "earlier_estimate"] | str | None
    before_revision: Decimal | None


class CalendarInput(Model):
    series_id: str
    period: dt.date
    value: Decimal
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str


class CalendarFigure(Model):
    id: str
    name: str
    impact: Literal["high", "medium", "low"] | str
    series_id: str | None
    unit: str | None
    status: Literal["upcoming", "awaiting", "released", "missed"] | str | None
    period: dt.date | None
    actual: CalendarActual | None
    forecast: CalendarForecast | None
    surprise: CalendarSurprise | None
    previous: CalendarPrevious | None
    forecasts: list[CalendarForecast] | None = None
    inputs: list[CalendarInput] | None = None


class CalendarEvent(Model):
    id: str
    release: CalendarRelease
    date: dt.date
    scheduled_at: Instant | None
    time_source: Literal["publisher", "record", "usual"] | str | None
    confirmed: bool
    period: dt.date | None
    period_end_date: dt.date | None
    status: Literal["upcoming", "awaiting", "released", "missed", "removed"] | str | None
    statement_id: str | None
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str
    figures: list[CalendarFigure]


class FilingCompany(Model):
    cik: str
    name: str | None


class FilingDocument(Model):
    source_url: str
    tickers: list[str]


class Filing(Model):
    id: str
    form: str
    items: list[str]
    ciks: list[str]
    companies: list[FilingCompany]
    company_count: int
    title: str
    filing_date: dt.date | None
    accepted_at: Instant
    report_date: dt.date | None
    primary_document: str | None
    tickers: list[str]
    documents: list[FilingDocument]
    source_url: str
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str
    first_known_at: Instant


class CotGroupCotIndex(Model):
    weeks_26: Decimal | None
    weeks_52: Decimal | None
    weeks_156: Decimal | None


class CotGroup(Model):
    long: Decimal
    short: Decimal
    spreading: Decimal | None
    net: Decimal
    net_change: Decimal | None
    net_percent_of_open_interest: Decimal | None
    cot_index: CotGroupCotIndex


class CotReport(Model):
    root: str
    report: Literal["tff", "disaggregated", "legacy"] | str
    form: Literal["futures", "combined"] | str
    market_code: str
    market_name: str
    report_date: dt.date
    open_interest: Decimal
    groups: dict[str, CotGroup]
    known_at: Instant
    known_at_basis: Literal["published", "captured", "conservative"] | str
