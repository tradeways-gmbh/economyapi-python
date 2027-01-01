# Economy API for Python

The official Python client for [Economy API](https://economyapi.com). Fetch economic and market data, track revisions and see what was known on any given date.

[API reference](https://economyapi.com/reference) · [Free sample](https://economyapi.com/sample) · [MCP server](https://economyapi.com/mcp-server)

**Example notebook:** [US Payroll Revisions: what the market saw vs. what the data says today](https://github.com/tradeways-gmbh/economyapi-python/blob/main/notebooks/us-payroll-revisions.ipynb). Compares the US job numbers reported on release day with the revised figures published two months later, using the free payroll CSV.

## Quickstart

Install the client with Python 3.11 or later.

```sh
pip install economyapi
```

[Sign in](https://economyapi.com/sign-in), create a key in [your account](https://economyapi.com/account) and paste it when the script prompts you. The Free sample covers September 1 through December 18, 2026.

### How did the US jobs estimate change?

The Bureau of Labor Statistics first reported September payrolls in October, then revised the estimate in November and December. This example retrieves all three estimates for the same month.

```python
from getpass import getpass

from economyapi import EconomyApi

with EconomyApi(api_key=getpass("API key: ")) as client:
    estimates = client.series.versions(
        "bls/nonfarm-payrolls",
        from_="2026-09-01",
        to="2026-09-01",
        # as_of="2026-11-01T00:00:00Z",
    )
    for row in estimates:
        print(row.known_at.date(), row.value)
```

Each row shows when the estimate became available and the number of jobs in thousands.

**What did we know on November 1?** Uncomment the `as_of` line and run the script again. You’ll see only the October estimate. This keeps later revisions out of a backtest.

## Using the client in a project

Set `ECONOMYAPI_API_KEY` in your environment to use `EconomyApi()` without a prompt.

- Use `client.series.observations()` for one value per period or `client.series.versions()` for the full revision history.
- For pandas, run `pip install 'economyapi[pandas]'` and call `.to_df()` on the results.
- `AsyncEconomyApi` has the same methods for `asyncio`.
- Run `economyapi sync` to generate all the methods available to your key. Then import `EconomyApi` from `economyapi_account`.

## Connect an AI assistant

The MCP server works with the same key. [Its page](https://economyapi.com/mcp-server) shows the setup for Claude Code and other clients. For Codex, set `ECONOMYAPI_API_KEY` and run:

```sh
codex mcp add economyapi \
  --url https://api.economyapi.com/v2/mcp \
  --bearer-token-env-var ECONOMYAPI_API_KEY
```

Try asking “How did the September 2026 US payroll estimate change between October and December?”

## License

The Python client is [MIT licensed](https://github.com/tradeways-gmbh/economyapi-python/blob/main/LICENSE). The [data terms](https://economyapi.com/terms) allow the Free sample for evaluation only.

[Changelog](https://github.com/tradeways-gmbh/economyapi-python/blob/main/CHANGELOG.md)
