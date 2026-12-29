# Generated; do not edit.
from __future__ import annotations

from economyapi._read import AsOf, Day, Many
from economyapi._sync.client import BaseClient, Resource
from economyapi._sync.transport import Pager, Transport

from .. import _reads as reads
from .. import models


class AccountReads(Resource):
    def get(self, *, as_of: AsOf | None = None) -> models.Account:
        "Your account"
        return self._transport.one(reads.GET_ACCOUNT, as_of=as_of)


class SeriesReads(Resource):
    def list(
        self,
        *,
        publisher: Many | None = None,
        economy: Many | None = None,
        topic: Many | None = None,
        impact: Many | None = None,
        q: str | None = None,
        as_of: AsOf | None = None,
        page_size: int | None = None,
    ) -> Pager[models.Series]:
        "Series"
        return self._transport.rows(
            reads.LIST_SERIES,
            publisher=publisher,
            economy=economy,
            topic=topic,
            impact=impact,
            q=q,
            as_of=as_of,
            page_size=page_size,
        )

    def get(self, id: str, *, as_of: AsOf | None = None) -> models.Series:
        "One series"
        return self._transport.one(reads.GET_SERIES, id, as_of=as_of)

    def observations(
        self,
        id: str,
        *,
        from_: Day | None = None,
        to: Day | None = None,
        as_of: AsOf | None = None,
        page_size: int | None = None,
    ) -> Pager[models.Observation]:
        "Observations of a series"
        return self._transport.rows(
            reads.LIST_SERIES_OBSERVATIONS, id, from_=from_, to=to, as_of=as_of, page_size=page_size
        )

    def versions(
        self,
        id: str,
        *,
        from_: Day | None = None,
        to: Day | None = None,
        as_of: AsOf | None = None,
        page_size: int | None = None,
    ) -> Pager[models.Observation]:
        "Versions of a series' observations"
        return self._transport.rows(
            reads.LIST_SERIES_VERSIONS, id, from_=from_, to=to, as_of=as_of, page_size=page_size
        )


class CalendarReads(Resource):
    def list(
        self,
        *,
        economy: Many | None = None,
        kind: Many | None = None,
        publisher: Many | None = None,
        impact: Many | None = None,
        release: Many | None = None,
        from_: Day | None = None,
        to: Day | None = None,
        as_of: AsOf | None = None,
        include: Many | None = None,
        page_size: int | None = None,
    ) -> Pager[models.CalendarEvent]:
        "Calendar events"
        return self._transport.rows(
            reads.LIST_CALENDAR_EVENTS,
            economy=economy,
            kind=kind,
            publisher=publisher,
            impact=impact,
            release=release,
            from_=from_,
            to=to,
            as_of=as_of,
            include=include,
            page_size=page_size,
        )


class FilingsReads(Resource):
    def list(
        self,
        *,
        ticker: str | None = None,
        cik: str | None = None,
        form: Many | None = None,
        item: str | None = None,
        from_: AsOf | None = None,
        to: AsOf | None = None,
        as_of: AsOf | None = None,
        page_size: int | None = None,
    ) -> Pager[models.Filing]:
        "Company filings"
        return self._transport.rows(
            reads.LIST_FILINGS,
            ticker=ticker,
            cik=cik,
            form=form,
            item=item,
            from_=from_,
            to=to,
            as_of=as_of,
            page_size=page_size,
        )


class FuturesReads(Resource):
    def cot(
        self,
        root: str,
        *,
        report: str | None = None,
        form: str | None = None,
        from_: Day | None = None,
        to: Day | None = None,
        as_of: AsOf | None = None,
        page_size: int | None = None,
    ) -> Pager[models.CotReport]:
        "Commitments of Traders reports of a futures root"
        return self._transport.rows(
            reads.LIST_FUTURES_COT,
            root,
            report=report,
            form=form,
            from_=from_,
            to=to,
            as_of=as_of,
            page_size=page_size,
        )


class EconomyApi(BaseClient):
    __doc__ = BaseClient.__doc__

    def _add_reads(self, transport: Transport) -> None:
        self.account = AccountReads(transport)
        self.series = SeriesReads(transport)
        self.calendar = CalendarReads(transport)
        self.filings = FilingsReads(transport)
        self.futures = FuturesReads(transport)
