# Data Connectors

AI Trading Forecast for Options uses a connector-based data layer so the default educational connector can be replaced with a licensed commercial provider.

## Default Demo Connector

`YahooDemoConnector` may load:

- underlying OHLCV data from Yahoo Finance-style chart endpoints;
- option-chain rows from Yahoo Finance-style options endpoints;
- cached CSV files from `data/market_cache` if a prior download exists;
- a clearly labeled synthetic educational option-chain fallback if online option-chain data is unavailable.

The fallback option chain is not market data. It exists only so users can explore the workflow mechanics without live options data.

## Commercial Use

The default Yahoo Finance / yfinance-style connector is for educational, research, demonstration, and personal analysis workflows only.

It is not intended for commercial use, redistribution, production trading systems, client-facing financial products, paid advisory services, or institutional use.

Commercial, professional, institutional, client-facing, or production users must remove or disable the default connector and implement a properly licensed commercial market-data and options-data connector.

Do not imply that Yahoo, Yahoo Finance, or yfinance sponsors, endorses, licenses, or supports this app.

## Required OHLCV Schema

Commercial OHLCV connectors must return a `pandas.DataFrame` indexed by timestamp with these columns:

- `open`
- `high`
- `low`
- `close`
- `volume`
- `symbol`
- `interval`
- `source`

Timestamp format should be timezone-aware ISO-compatible datetimes where possible.

## Required Option-Chain Schema

Commercial options connectors must return a `pandas.DataFrame` with these fields:

- `contract_symbol`
- `symbol`
- `option_type`
- `expiration`
- `dte`
- `strike`
- `bid`
- `ask`
- `mid`
- `spread`
- `spread_pct`
- `volume`
- `open_interest`
- `implied_volatility`
- `delta`
- `theta`
- `vega`
- `intrinsic_value`
- `extrinsic_value`
- `moneyness`
- `underlying_price`
- `source`

## Configuration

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

Do not commit real API keys.

