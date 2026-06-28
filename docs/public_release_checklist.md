# Public Release Checklist

Before publishing this repository publicly:

- Confirm README includes the data source and commercial use notice.
- Confirm Yahoo/yfinance-style access is described only as educational/demo/personal research connector behavior.
- Confirm no claim is made that Yahoo data or options data is licensed for commercial use.
- Confirm commercial users are told to remove or disable the default connector and use a licensed commercial market-data and options-data provider.
- Confirm no Yahoo data, option-chain data, private output packages, or cached market data are committed.
- Confirm no private manuscript text is included.
- Confirm no private paths, tokens, credentials, or API keys are included.
- Confirm no live broker execution code is included.
- Confirm reports state that outputs are educational, research, simulation, and paper-trading only.
- Confirm tests pass with `pytest`.
- Confirm `outputs/`, `data/market_cache/`, and `.env` remain ignored.

