# Changelog

During the API v2 beta, minor releases can introduce breaking changes. Patch releases contain fixes and backward-compatible additions.

## 0.6.1 (2027-01-01)

`page.meta.coverage` now also comes with an empty page where the gaps of the data are not known. An empty page without it means that nothing existed.

An id that contains a slash, as some polls have, now reaches a read with one id in its path.

Adds the US Payroll Revisions example notebook (`notebooks/us-payroll-revisions.ipynb`).

## 0.6.0 (2026-12-29)

Use `client.account.get().history_from` for the first day of the sample. The account response no longer includes `sample.options_from`. If you generated a client for your account, run `economyapi sync` again.

The documentation now says which `period` a long-run forecast and a fiscal quarter of 13 or 14 weeks have, and that a filter by `publisher` includes company earnings in `client.series.list`.

## 0.5.0 (2026-12-29)

Every read now follows one set of names and rules, so most of them changed shape. If you generated your account’s client, run `economyapi sync` again.

In the eight methods of this package, whose names stay:

- A figure’s `actual` and `forecast` are objects with `value`, `text` and their clocks `known_at`, `known_at_basis`, `published_at` and `captured_at`. An actual also has the `missing_reason`. `released_at` is gone: read `actual.known_at`. `surprise` is an object with `value`, `text`, `known_at` and `known_at_basis`, and `previous` one with `value`, `text`, `of` and `before_revision`.
- An event’s `schedule_known_at` is its `known_at`, and its `period` is a date with `period_end_date` beside it. An event its publisher took off the schedule has the `status` `removed`, where it had `withdrawn`.
- A series has `coverage` with `first_period`, `point_in_time_from` and `gaps`, where it had the first two beside its other fields. Its `priority` is its `impact`, as field and as argument.
- An observation has `period_end_date`, the real end of a fiscal period, with `published_at` and `captured_at`. `missing_reason` is one of a fixed set. `client.series.versions` no longer takes `period`: give `from_` and `to`.
- In `client.filings.list`, give at most one of `ticker` and `cik`. A `ticker` names the companies that carried it at `as_of`, not those that carry it today. The case of `form` no longer matters, and an `item` that does not exist is refused. A filing has `first_known_at`, the `url` of its documents is `source_url`, and `listed_tickers` is gone.

In every read:

- `known_at` is the instant from which `as_of` shows a version, and `known_at_basis` says what it rests on: `published`, `captured` or `conservative`. `first_known_at`, where a read has it, is the `known_at` of the first version. `captured_at` is when a version reached the API live, and `None` for history added later.
- `page.meta.coverage` says what is held where a request reaches before it or into a gap, on most lists. It replaces `page.meta.point_in_time_from`. An empty page without it means that nothing existed, as long as the gaps of the data are known. In a generated client, `coverage.list` states the coverage of the data behind the other reads, with `gaps` as `None` where they are not known.
- `page.meta.left_out` names what a default left out and the argument that includes it, such as company earnings in `client.series.list`.
- An id, symbol or code that names nothing raises `InvalidRequestError` when you filter by it, where the list was empty before. The message names the read that lists the valid ones, and `error.param` the argument. A mistyped US state or country is refused likewise. An unknown series raises `NotFoundError`, as before.

In a generated client:

- A thing that left its list keeps its last state and says so with the `status` `removed`. This replaces the fields `listed`, `withdrawn` and `removed` that were true or false, and the statuses `unlisted` in short disclosures, managers’ transactions and major holdings, `dropped` in rule reviews and `closed` in takeover offers. Lists take `status` with `listed`, the default, `removed` or `any`, in place of `listed=False`. Where `status` already says something else, as for IPOs and drug shortages, `removed` and `any` are further values of it. Managers’ transactions and major holdings take `status` in place of `current`.
- Enforcement actions, work stoppages, foreign agents, audit inspections and IPOs now leave out what left the list. Ask with `status="any"` to get it too.
- The history of a security raises `NotFoundError` for a symbol or code its data never named, where it was empty before: short interest, short sale volume, short sales, short totals, borrow rates, stock loans, fails to deliver and off-exchange volume.
- A link to a publication is `source_url`, where many reads had `url`. `published_date` is `publication_date`, or `dissemination_date` for independent expenditures. `filed_date` is `filing_date`, and `starts_at` and `ends_at` are `start_at` and `end_at`.
- These are text now: the `event_id` of drug recalls, conflict events and over-the-counter securities, the `report_id` of campaign finance and the `number` of a bill. A drug submission’s `number` is `submission_number`. The number of `trades` in a market candle is a `Decimal`.
- `include` names the field it adds: `profile` for sanctions and restricted parties, `recall_details` for recalls, `member_votes` for votes of the House, `approval_statement` for devices and `service_providers` for a fund’s census. News has its full texts with `include="documents"` alone, and its `listed_at` is `first_known_at`.
- `short_totals.ranking`, `short_totals.history`, `short_sales.ranking` and `short_sales.history` take the publisher first, such as `"asic"`, before the code. The single accounts of a credit union moved from `credit_unions.financials` to `credit_unions.account_values`. `market_structure.list` takes `symbol` in place of `ticker`. Advisers, funds and private credit funds are searched with `name` in place of `q`.
- The versions of a calendar event also list each actual a figure showed, so a first print stays readable after a correction. More reads have versions, such as `futures.cot_versions`, `enforcement_actions.versions`, `polls.versions` and `trading_halts.versions`.
- An update has `logged_at` in place of `known_at`. Its list takes `from_` to enter the log at an instant. A revision’s `previous` is the same object as a figure’s. A news update says `action` (`added`, `changed`, `text`) in place of `change`.
- A feed entry has `captured_at` in place of `occurred_at`, and `logged_at`. Its stream yields the entry itself with `status`: `listed` for one that is new or changed, `removed` for one that left the feed. That one comes once more as it last looked, where it was `None` before.
- In the sanctions reads, `program` and `list` match in any case, and `sanctions.programs` and `sanctions.lists` list the valid ones. In the profile of an entry, `title` is `position`, `lists` is `listings` with the day of each, `expiry_date` is `expiration_date`, and a feature’s `value`, `from` and `to` are `text`, `earliest_date` and `latest_date`. Restricted parties have `list` in place of `list_name` and `type` in place of `kind`.
- Short interest’s `change` is `short_shares_change`. Read `page.meta.panel_measures` in place of `page.meta.measures`.
- A futures root’s coverage gives `first_date` and `last_date` in place of `from_` and `through` for reports, open interest and options, and `start_at` and `end_at` for volatility. Its `open_interest` is `open_interest_dates`, and in positioning it is `open_interest_history`.
- Use `issuer_cik` in place of `subject_cik` for beneficial ownership and `action` in place of `change` for reportable securities. An insider filing’s `holdings` is `security_holdings`. Read `quantity` in place of `shares` for an insider’s trades and holdings, which can also count options or other units.

## 0.4.1 (2026-12-27)

- Account tiers now include `business` for internal use. Personal accounts still report `private`.

## 0.4.0 (2026-12-27)

- Remove `evidence` from your `include` arguments. Responses no longer contain this field. Series and calendar events no longer have a `source_url`. Use the publisher ID for attribution.
- If you generated your account’s client, run `economyapi sync` again.

## 0.3.0 (2026-12-27)

The package now includes eight methods for accounts, series, calendars, Commitments of Traders and filings. If your code uses any other, run `economyapi sync` in your project and import `EconomyApi`, `AsyncEconomyApi` and `models` from `economyapi_account` instead of `economyapi`. Imports of errors stay as they are.

Also changed:

- `client.filings.list` answers every form a company filed since 1993, where it answered 8-K filings alone: add `form=["8-K", "8-K/A"]` for those. A filing also states its `companies`, `filing_date`, `report_date` and `primary_document`.
- `client.futures.cot` reaches back to 1986 with `report="legacy"` and to June 2006 with the others, or to the first report of the market. It covers seven more roots, traded in London, such as `B` (Brent) and `G` (gasoil), since 2011. `long` and `short` can be negative in a few reports from 1987 to 1989.
- `client.series.list(topic="forecasts")` lists surveys of forecasters and central bank projections. A period is the one a value is a forecast of, and `versions` answers what each round expected. A forecast for several years or the longer run has a period for each round instead, the quarter it was made in.

## 0.2.0 (2026-12-24)

- Full texts are returned only on request.

## 0.1.2 (2026-12-24)

- `page.meta.point_in_time_from` on the pages of `series.observations` and `series.versions`: the instant from which the values of the series are known.
- The documentation link leads to the documentation of version 2.
- The README marks examples that require full access.
- `released_at` of a calendar figure is the instant from which `as_of` shows its `actual`, and no longer null for a released figure.

## 0.1.1 (2026-12-24)

The package page links to the documentation, and this list of changes begins. The client itself is unchanged.

## 0.1.0 (2026-12-24)

First release.
