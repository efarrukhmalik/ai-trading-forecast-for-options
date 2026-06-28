# AI Trading Forecast for Options

AI Trading Forecast for Options is a free public desktop app for practicing structured options analysis. It combines an underlying-market review, a baseline forecast scenario, option-chain filtering, paper-only strategy planning, risk checks, guardrails, charts, CSV/JSON outputs, and Word/Markdown reports.

The app is designed for education, research, demonstration, personal analysis, simulation, and paper-trading practice. It does not include live broker execution.

## What The App Does

- Loads underlying OHLCV data through a connector-based data layer.
- Builds Structure, Setup, and Execution profiles for the underlying.
- Creates a baseline underlying forecast scenario.
- Loads an option chain or a clearly labeled educational fallback chain when online option data is unavailable.
- Filters contracts by expiration, bid/ask spread, volume, open interest, delta, and implied volatility.
- Builds a paper-only options plan such as a debit call spread, debit put spread, or range watchlist.
- Calculates example max loss, breakeven, estimated payoff, and contract count under a 1% account-risk limit.
- Generates PNG charts, CSV tables, JSON decision summaries, Word reports, and Markdown reports.

## Public Project Positioning

AI Trading Forecast for Options is a separate free public educational/research tool. It is optional and can be used independently of any book, course, or commercial manuscript. Traders may also use their own charting platforms, spreadsheets, notebooks, brokerage paper-trading tools, or analysis software.

No private manuscript text, private paths, tokens, credentials, broker integration, or proprietary market-data redistribution should be committed to this repository.

## Supported Default Underlyings

`SPY`, `QQQ`, `IWM`, `DIA`, `AAPL`, `MSFT`, `NVDA`, `TSLA`, `AMD`, `META`, `AMZN`, `NFLX`, `GOOGL`, `JPM`, `XLE`, `XLK`, `XLF`, `GLD`, `TLT`

Users can type a custom underlying symbol. The default app is designed around optionable stocks and ETFs.

## Data Source and Commercial Use Notice

The app may include a default Yahoo Finance / yfinance-style connector for educational, research, demonstration, and personal analysis workflows.

This default connector is not intended for commercial use, redistribution, production trading systems, client-facing financial products, paid advisory services, or institutional use.

If you use this app for commercial, professional, institutional, client-facing, or production purposes, you must remove or disable the default Yahoo Finance / yfinance-style connector and replace it with a properly licensed commercial market-data and options-data connector. You are also responsible for complying with all market-data vendor terms, exchange rules, redistribution restrictions, and applicable laws.

Do not imply that Yahoo, Yahoo Finance, or yfinance sponsors, endorses, licenses, or supports this app.

See [docs/data_connectors.md](docs/data_connectors.md) for connector details.

## Install

```bat
setup_windows.bat
```

Or manually:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

## Run

```bat
START_HERE_RUN_VISIBLE_APP.cmd
```

This opens the native Windows form. You can also use `run_app.bat`.

The form calls the Python analysis backend and shows the generated Word `.docx` report path after each completed run.

For command-line automation:

```bat
python scripts\run_analysis_cli.py --symbol SPY
```

## Outputs

Each run creates a folder like:

```text
outputs/
  SPY_20260628_103000/
    data/
    figures/
    tables/
    reports/
    json/
    logs/
```

Generated outputs include underlying charts, option-chain charts, payoff charts, OHLCV CSV files, option-chain CSV files, forecast CSV files, decision JSON, guardrail logs, a Word `.docx` report, and a Markdown report.

## Configuration

Copy `.env.example` or `appsettings.example.json` to a private local config if needed. Do not commit real secrets.

Default:

```text
DATA_CONNECTOR=demo_yahoo
```

Commercial placeholder:

```text
DATA_CONNECTOR=commercial_provider
COMMERCIAL_PROVIDER_NAME=
COMMERCIAL_PROVIDER_API_KEY=
COMMERCIAL_PROVIDER_BASE_URL=
```

Commercial users should remove or disable `YahooDemoConnector` from their deployment and configure a licensed commercial market-data and options-data connector before any professional, client-facing, institutional, production, or paid use.

## Build / Packaging

This public source release is intended to run through:

```bat
setup_windows.bat
START_HERE_RUN_VISIBLE_APP.cmd
```

A single-file EXE packaging workflow is not included yet. The current visible desktop launcher uses PowerShell Windows Forms plus a Python analytics backend.

## Limitations

- The default connector is intended for educational/demo/personal research workflows.
- Options data availability varies by symbol, expiration, provider, and endpoint.
- If online options data is unavailable, the app may use a clearly labeled synthetic educational fallback chain.
- Forecasts and option plans are scenario estimates, not predictions, recommendations, or guarantees.
- The app does not place trades, connect to brokers, or manage live accounts.

## Risk Note

Options trading involves risk and can result in the loss of the entire premium paid or more depending on structure. This app is a planning and learning tool. It does not provide financial advice, guarantee results, or replace independent judgment.

## Contributing

Issues and pull requests are welcome. Keep contributions public-safe: no secrets, no private data, no broker execution, and no proprietary market-data redistribution.

## License

MIT License. See [LICENSE](LICENSE).
