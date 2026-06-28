from __future__ import annotations

from pathlib import Path

import pandas as pd

from ai_trading_forecast_for_options.analysis.connectors import DataConnector, get_data_connector
from ai_trading_forecast_for_options.config.settings import load_settings


def load_market_data(
    symbol: str,
    profile_key: str,
    cache_dir: str | Path | None = None,
    connector: DataConnector | None = None,
) -> pd.DataFrame:
    """Load OHLCV data through the configured connector.

    The default connector is ``YahooDemoConnector`` and is intended only for
    educational/demo/personal research workflows. Commercial users must replace
    it with a licensed provider connector and must not redistribute Yahoo data.
    """

    if connector is not None:
        return connector.load_ohlcv(symbol, profile_key)
    settings = load_settings()
    if cache_dir is not None:
        settings = settings.__class__(
            data_connector=settings.data_connector,
            commercial_provider_name=settings.commercial_provider_name,
            commercial_provider_api_key=settings.commercial_provider_api_key,
            commercial_provider_base_url=settings.commercial_provider_base_url,
            market_data_cache_dir=str(cache_dir),
        )
    return get_data_connector(settings).load_ohlcv(symbol, profile_key)


def load_option_chain(
    symbol: str,
    underlying_price: float,
    cache_dir: str | Path | None = None,
    connector: DataConnector | None = None,
) -> pd.DataFrame:
    """Load option-chain data through the configured connector.

    The default connector may return a Yahoo-style demo chain, cached chain, or
    clearly labeled synthetic educational fallback when online options data is
    unavailable. Commercial users must replace it with a licensed provider.
    """

    if connector is not None:
        return connector.load_option_chain(symbol, underlying_price)
    settings = load_settings()
    if cache_dir is not None:
        settings = settings.__class__(
            data_connector=settings.data_connector,
            commercial_provider_name=settings.commercial_provider_name,
            commercial_provider_api_key=settings.commercial_provider_api_key,
            commercial_provider_base_url=settings.commercial_provider_base_url,
            market_data_cache_dir=str(cache_dir),
        )
    return get_data_connector(settings).load_option_chain(symbol, underlying_price)
