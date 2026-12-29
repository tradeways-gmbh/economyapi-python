# Economy API for Python

Use [Economy API](https://economyapi.com) to look up official economic and market data, trace revisions and see what was known on a particular date.

[API reference](https://economyapi.com/reference) · [Free sample](https://economyapi.com/sample) · [MCP server](https://economyapi.com/mcp-server)

## Install

The client requires Python 3.11 or later.

```sh
python -m pip install economyapi
```

For data frames, install `python -m pip install 'economyapi[pandas]'`.

## First request with the Free sample

[Sign in](https://economyapi.com/sign-in) and create a key in [your account](https://economyapi.com/account). Set the `ECONOMYAPI_API_KEY` environment variable in the shell where you run Python. In Bash or Zsh, you can paste the key at a hidden prompt.

```sh
export ECONOMYAPI_API_KEY="$(python -c 'from getpass import getpass; print(getpass("Economy API key: "))')"
```

Print the US Consumer Price Index for each available month and the time each value became known.

```python
from economyapi import EconomyApi

with EconomyApi() as client:
    for row in client.series.observations("bls/cpi", from_="2026-09-01"):
        print(row.period, row.value, row.known_at)
```

The [Free sample](https://economyapi.com/sample) covers 1 September 2026 through 18 December 2026 at 18:00 UTC. You can use it to evaluate the data and test integrations. You cannot redistribute the data or use it in production. The sample includes Commitments of Traders for GC and 6E. Filings, options and futures open interest require a paid plan.

## Connect an MCP client

The [MCP server](https://economyapi.com/mcp-server) accepts the same key over Streamable HTTP. You can connect without installing Python. In a client that supports `mcpServers` and HTTP headers, replace `YOUR_API_KEY` in your private configuration. Keep it out of version control.

```json
{
  "mcpServers": {
    "economyapi": {
      "url": "https://api.economyapi.com/v2/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_API_KEY"
      }
    }
  }
}
```

Try asking “Which US consumer price index figures were available on 15 December 2026?”

## Python methods

The package includes eight methods. Run [`economyapi sync`](#every-read-of-your-account) to generate the full client for your key.

| Method                                   | Answers                                           |
| ---------------------------------------- | ------------------------------------------------- |
| `client.account.get`                     | what your key reads                               |
| `client.series.list`, `get`              | economic series                                   |
| `client.series.observations`, `versions` | their values, and every revision                  |
| `client.calendar.list`                   | releases with actual, forecast and previous value |
| `client.futures.cot`                     | Commitments of Traders by futures root            |
| `client.filings.list`                    | SEC filings of a company or form                  |

## Quickstart

Find US inflation series. The client fetches each page as you iterate. You can also pass the key directly with `EconomyApi(api_key=…)`.

```python
from economyapi import EconomyApi

client = EconomyApi()

for series in client.series.list(economy="US", topic="inflation"):
    print(series.id, series.name, series.unit)
```

Load every revision of a series into a data frame. `from_` may lie as far back as your key reads:

```python
frame = client.series.versions("bls/cpi", from_="2026-09-01").to_df()
```

Values are exact `Decimal` numbers on a row and `float64` in a data frame; `to_df(decimals=True)` keeps them exact.

The async client has the same methods:

```python
import asyncio

from economyapi import AsyncEconomyApi


async def main():
    async with AsyncEconomyApi() as client:
        account = await client.account.get()
        print(account.tier, account.history_from)
        async for series in client.series.list(publisher="bls"):
            print(series.id)


asyncio.run(main())
```

## Calendar

Events hold their figures: actual, forecast, surprise and previous value. A range may lie ahead:

```python
for event in client.calendar.list(economy="US", impact="high", from_="2026-12-01"):
    print(event.date, event.scheduled_at, event.release.name)
    for figure in event.figures:
        actual = figure.actual
        if actual:
            print("  ", figure.name, actual.value, actual.known_at, actual.captured_at)
```

An actual and a forecast carry clocks of their own. `known_at` is the instant from which `as_of` shows the value, and `captured_at` is when it reached the API live: `None` means it was added later. The versions of an event, a read of your account’s client, list every actual it showed, the first print first.

Company earnings appear only with `kind="earnings"`.

## Commitments of Traders

```python
reports = client.futures.cot("GC", from_="2026-09-01").to_df()
print(reports[["report_date", "groups.managed_money.net"]])
```

`report="legacy"` reaches back to 1986, the other reports to June 2006.

## Filings

_Needs full access: a test key does not read filings._

```python
for filing in client.filings.list(ticker="NVDA", form=["10-K", "10-Q"]):
    print(filing.filing_date, filing.form, filing.primary_document)
```

Name a company by `ticker` or `cik`. You can also give a `form` alone or with either one.

## Every read of your account

After signing in, create a key on your account page. Set `ECONOMYAPI_API_KEY` and run this command in your project directory.

```sh
economyapi sync
```

The command reads the API description for your key and writes a local Python package called `economyapi_account/`. It contains only the methods and models your key can access. It stores no credentials. Its own `.gitignore` keeps the files out of Git by default.

Import `EconomyApi`, `AsyncEconomyApi` and `models` from `economyapi_account`. Keep importing exceptions such as `ApiError` from `economyapi`. Both clients read `ECONOMYAPI_API_KEY` when you create them.

Run the command on each machine and again when your access or the API changes. Restart your interpreter to use the new types.

## Point in time

With `as_of`, an answer holds only what was known at that instant. Set it for one call or for the whole client:

```python
then = client.series.observations("bls/cpi", as_of="2026-12-15T00:00:00Z").to_df()

backtest = EconomyApi(as_of="2026-12-15T00:00:00Z")
```

A `datetime` works too, if it has a time zone.

The values of many series are known only from the day the API first read them, however far back their periods go. As of an earlier instant such a series is empty. `coverage.point_in_time_from` of a series says from when its values are known, and a page of its observations or versions that reaches before it says so in `meta.coverage`:

```python
history = client.series.observations("eurostat/ea-hicp-final", as_of="2026-10-01T00:00:00Z")
for page in history.pages():
    print(len(page.data), page.meta.coverage)  # 0 rows, known from November 2026 on
```

## Pages

```python
for page in client.series.list().pages():
    print(page.meta.as_of, len(page.data), page.meta.next_cursor)
```

`pages(cursor=…)` continues after a page you read earlier.

## Errors

```python
from economyapi import ApiError, NotFoundError, RateLimitedError

try:
    client.series.get("bls/no-such-series")
except NotFoundError:
    print("It does not exist, or your key does not read it.")
except RateLimitedError as error:
    print(f"No requests left today; try again in {error.retry_after} seconds.")
except ApiError as error:
    print(error.code, error.message, error.param, error.request_id)
```

Connection errors, server errors and short rate limits are retried before anything is raised (`max_retries`, 5 by default). `ConnectionFailedError` says the API could not be reached; `EconomyApiError` is the base of all of them.

New fields and new values of an enumeration can appear in the API at any time. The client accepts both.

See the [API reference](https://economyapi.com/reference) for request parameters and example responses.

## Changes

While version 2 of the API is in beta, a new second number (0.2.0) can break your code; a new third number (0.1.1) only adds or repairs.

### 0.6.0 (2026-12-29)

Use `client.account.get().history_from` for the first day of the sample. The account response no longer includes `sample.options_from`. If you generated a client for your account, run `economyapi sync` again.

### 0.5.0 (2026-12-29)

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

### 0.4.1 (2026-12-27)

- Account tiers now include `business` for internal use. Personal accounts still report `private`.

### 0.4.0 (2026-12-27)

- Remove `evidence` from your `include` arguments. Responses no longer contain this field. Series and calendar events no longer have a `source_url`. Use the publisher ID for attribution.
- If you generated your account’s client, run `economyapi sync` again.

### 0.3.0 (2026-12-27)

The package now has only the reads listed at the top. If your code uses any other, run `economyapi sync` in your project and import `EconomyApi`, `AsyncEconomyApi` and `models` from `economyapi_account` instead of `economyapi`. Imports of errors stay as they are. “Every read of your account” above has the steps.

Also changed:

- `client.filings.list` answers every form a company filed since 1993, where it answered 8-K filings alone: add `form=["8-K", "8-K/A"]` for those. A filing also states its `companies`, `filing_date`, `report_date` and `primary_document`.
- `client.futures.cot` reaches back to 1986 with `report="legacy"` and to June 2006 with the others, or to the first report of the market. It covers seven more roots, traded in London, such as `B` (Brent) and `G` (gasoil), since 2011. `long` and `short` can be negative in a few reports from 1987 to 1989.
- `client.series.list(topic="forecasts")` lists surveys of forecasters and central bank projections. A period is the one a value is a forecast of, and `versions` answers what each round expected.

### 0.2.0 (2026-12-24)

- Full texts are returned only on request.

### 0.1.2 (2026-12-24)

- `page.meta.point_in_time_from` on the pages of `series.observations` and `series.versions`: the instant from which the values of the series are known.
- The documentation link leads to the documentation of version 2.
- The examples here run with a test key, or say that they need full access.
- `released_at` of a calendar figure is the instant from which `as_of` shows its `actual`, and no longer null for a released figure.

### 0.1.1 (2026-12-24)

The package page links to the documentation, and this list of changes begins. The client itself is unchanged.

### 0.1.0 (2026-12-24)

First release.
