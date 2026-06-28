from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd

from ai_trading_forecast_for_options.config.profiles import TIMEFRAME_PROFILES
from ai_trading_forecast_for_options.config.settings import AppSettings, load_settings
from ai_trading_forecast_for_options.config.symbols import infer_asset_class
from ai_trading_forecast_for_options.utils.files import ensure_dir, safe_symbol_token


APP_USER_AGENT = "AITradingForecastForOptions/0.1"


class DataConnector(ABC):
    """Market-data connector contract.

    Implementations must return an OHLCV DataFrame indexed by timestamp with
    columns: open, high, low, close, volume. Connector code may add attrs such
    as source, symbol, profile_key, and cache_used for reporting.

    Options-aware implementations must also return an option-chain DataFrame
    with the columns documented in docs/data_connectors.md. The default Yahoo
    style connector is for educational/demo/personal research workflows only.
    """

    name = "base"

    @abstractmethod
    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        raise NotImplementedError

    @abstractmethod
    def load_option_chain(self, symbol: str, underlying_price: float) -> pd.DataFrame:
        raise NotImplementedError


class YahooDemoConnector(DataConnector):
    """Educational/demo Yahoo Finance style connector.

    This connector is for educational, demonstration, and personal research use
    only. It should not be used to build commercial products, production trading
    systems, paid advisory services, or institutional workflows. The app does
    not redistribute Yahoo data; it writes local analysis outputs for the user.
    Commercial users must implement or configure a properly licensed commercial
    data connector.
    """

    name = "demo_yahoo"

    def __init__(self, cache_dir: str | Path = "data/market_cache") -> None:
        self.cache_dir = Path(cache_dir)

    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        asset_class = infer_asset_class(symbol)
        errors: list[str] = []
        try:
            frame = self._download_yahoo_chart(symbol, profile_key)
            frame = self._filter_regular_session(frame, asset_class)
            frame.attrs["asset_class"] = asset_class
            self._write_cache(frame, symbol, profile_key, asset_class)
            return frame
        except Exception as exc:
            errors.append(f"Yahoo Finance chart API: {exc}")
            time.sleep(0.2)

        cached = self._read_cache(symbol, profile_key, asset_class)
        if cached is not None:
            cached.attrs["asset_class"] = asset_class
            cached.attrs["download_errors"] = errors
            return cached

        raise RuntimeError(
            f"Data unavailable for {symbol} {profile_key}. "
            "Yahoo download failed and no cached CSV was found. "
            f"Details: {'; '.join(errors)}"
        )

    def load_option_chain(self, symbol: str, underlying_price: float) -> pd.DataFrame:
        """Load a Yahoo-style option chain or a clearly labeled demo fallback.

        The fallback is synthetic educational data derived from the latest
        underlying price. It is not market data and is included only so users can
        explore app mechanics when an options endpoint is unavailable.
        """

        errors: list[str] = []
        try:
            chain = self._download_yahoo_options(symbol, underlying_price)
            self._write_option_cache(chain, symbol)
            return chain
        except Exception as exc:
            errors.append(f"Yahoo Finance options API: {exc}")

        cached = self._read_option_cache(symbol)
        if cached is not None:
            cached.attrs["download_errors"] = errors
            return cached

        fallback = self._synthetic_option_chain(symbol, underlying_price)
        fallback.attrs["download_errors"] = errors
        return fallback

    def _cache_paths(self, symbol: str, profile_key: str) -> tuple[Path, Path]:
        profile = TIMEFRAME_PROFILES[profile_key]
        stem = f"{safe_symbol_token(symbol)}_{profile.key}_{profile.yahoo_interval}_{profile.period}"
        return self.cache_dir / f"{stem}.csv", self.cache_dir / f"{stem}.json"

    def _option_cache_paths(self, symbol: str) -> tuple[Path, Path]:
        stem = f"{safe_symbol_token(symbol)}_option_chain"
        return self.cache_dir / f"{stem}.csv", self.cache_dir / f"{stem}.json"

    def _download_yahoo_chart(self, symbol: str, profile_key: str) -> pd.DataFrame:
        profile = TIMEFRAME_PROFILES[profile_key]
        encoded = quote(symbol, safe="")
        url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}"
            f"?range={profile.period}&interval={profile.yahoo_interval}&includePrePost=false&events=history"
        )
        request = Request(url, headers={"User-Agent": APP_USER_AGENT})
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))

        error = payload.get("chart", {}).get("error")
        if error:
            raise ValueError(str(error))
        result = payload.get("chart", {}).get("result") or []
        if not result:
            raise ValueError(f"Yahoo returned no chart result for {symbol}.")

        chart = result[0]
        timestamps = chart.get("timestamp") or []
        if not timestamps:
            raise ValueError(f"Yahoo returned no timestamps for {symbol} {profile.period} {profile.yahoo_interval}.")

        quote_data = chart["indicators"]["quote"][0]
        frame = pd.DataFrame(
            {
                "open": quote_data.get("open", []),
                "high": quote_data.get("high", []),
                "low": quote_data.get("low", []),
                "close": quote_data.get("close", []),
                "volume": quote_data.get("volume", []),
            },
            index=pd.to_datetime(timestamps, unit="s", utc=True),
        )
        timezone_name = chart.get("meta", {}).get("exchangeTimezoneName")
        if timezone_name:
            try:
                frame.index = frame.index.tz_convert(timezone_name)
            except Exception:
                pass
        frame.index.name = "timestamp"
        frame = frame.dropna(subset=["open", "high", "low", "close"])
        if frame.empty:
            raise ValueError(f"Yahoo returned only empty candles for {symbol}.")
        source = "Yahoo Finance chart API demo connector"
        frame["symbol"] = symbol
        frame["interval"] = profile.yahoo_interval
        frame["source"] = source
        frame.attrs["source"] = source
        frame.attrs["symbol"] = symbol
        frame.attrs["profile_key"] = profile_key
        frame.attrs["cache_used"] = False
        return frame

    def _filter_regular_session(self, frame: pd.DataFrame, asset_class: str) -> pd.DataFrame:
        if frame.empty or asset_class not in {"stock", "etf"}:
            return frame
        index = frame.index
        if index.tz is None:
            index = index.tz_localize("UTC")
        eastern = index.tz_convert("America/New_York")
        mask = (eastern.time >= pd.Timestamp("09:30").time()) & (
            eastern.time <= pd.Timestamp("16:00").time()
        )
        filtered = frame.loc[mask].copy()
        filtered.index = eastern[mask]
        filtered.index.name = "timestamp"
        filtered.attrs.update(frame.attrs)
        return filtered

    def _write_cache(self, frame: pd.DataFrame, symbol: str, profile_key: str, asset_class: str) -> None:
        if frame.empty:
            return
        csv_path, metadata_path = self._cache_paths(symbol, profile_key)
        ensure_dir(csv_path.parent)
        frame.reset_index().to_csv(csv_path, index=False)
        metadata = {
            "symbol": symbol,
            "profile_key": profile_key,
            "asset_class": asset_class,
            "source": frame.attrs.get("source", "Yahoo Finance chart API demo connector"),
            "cached_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "rows": len(frame),
            "first_timestamp": frame.index[0].isoformat(),
            "last_timestamp": frame.index[-1].isoformat(),
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    def _read_cache(self, symbol: str, profile_key: str, asset_class: str) -> pd.DataFrame | None:
        csv_path, metadata_path = self._cache_paths(symbol, profile_key)
        if not csv_path.exists():
            return None
        frame = pd.read_csv(csv_path)
        required = {"timestamp", "open", "high", "low", "close"}
        if frame.empty or not required.issubset(frame.columns):
            return None
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
        frame = frame.dropna(subset=["timestamp", "open", "high", "low", "close"])
        if frame.empty:
            return None
        frame = frame.set_index("timestamp")
        frame = self._filter_regular_session(frame, asset_class)
        metadata = {}
        if metadata_path.exists():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            except Exception:
                metadata = {}
        source = f"cached CSV from {metadata.get('source', 'Yahoo Finance chart API demo connector')}"
        profile = TIMEFRAME_PROFILES[profile_key]
        if "symbol" not in frame.columns:
            frame["symbol"] = symbol
        if "interval" not in frame.columns:
            frame["interval"] = profile.yahoo_interval
        if "source" not in frame.columns:
            frame["source"] = source
        frame.attrs["source"] = source
        frame.attrs["cache_path"] = str(csv_path)
        frame.attrs["cache_used"] = True
        frame.attrs["symbol"] = symbol
        frame.attrs["profile_key"] = profile_key
        return frame

    def _download_yahoo_options(self, symbol: str, underlying_price: float) -> pd.DataFrame:
        encoded = quote(symbol, safe="")
        first_url = f"https://query2.finance.yahoo.com/v7/finance/options/{encoded}"
        payload = self._read_json(first_url)
        result = self._option_result(payload, symbol)
        expiration_dates = result.get("expirationDates") or []
        selected = expiration_dates[:3] if expiration_dates else []
        rows: list[dict[str, object]] = []
        if not selected:
            selected = [None]
        for expiration in selected:
            url = first_url if expiration is None else f"{first_url}?date={expiration}"
            option_payload = self._read_json(url)
            option_result = self._option_result(option_payload, symbol)
            options = option_result.get("options") or []
            if not options:
                continue
            option_block = options[0]
            for option_type in ["calls", "puts"]:
                for item in option_block.get(option_type, []) or []:
                    rows.append(self._normalize_option_row(symbol, option_type[:-1], item, underlying_price))
        frame = pd.DataFrame(rows)
        if frame.empty:
            raise ValueError(f"Yahoo returned no option contracts for {symbol}.")
        source = "Yahoo Finance options API demo connector"
        frame["source"] = source
        frame.attrs["source"] = source
        frame.attrs["symbol"] = symbol
        frame.attrs["cache_used"] = False
        return self._finalize_option_chain(frame, symbol, source)

    def _read_json(self, url: str) -> dict[str, object]:
        request = Request(url, headers={"User-Agent": APP_USER_AGENT})
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    def _option_result(self, payload: dict[str, object], symbol: str) -> dict[str, object]:
        chain = payload.get("optionChain", {}) if isinstance(payload, dict) else {}
        error = chain.get("error") if isinstance(chain, dict) else None
        if error:
            raise ValueError(str(error))
        result = chain.get("result") if isinstance(chain, dict) else None
        if not result:
            raise ValueError(f"Yahoo returned no option result for {symbol}.")
        return result[0]

    def _normalize_option_row(
        self,
        symbol: str,
        option_type: str,
        item: dict[str, object],
        underlying_price: float,
    ) -> dict[str, object]:
        strike = float(item.get("strike") or 0)
        bid = float(item.get("bid") or 0)
        ask = float(item.get("ask") or 0)
        mid = (bid + ask) / 2 if ask > 0 else float(item.get("lastPrice") or 0)
        expiration_ts = item.get("expiration")
        expiration = pd.to_datetime(expiration_ts, unit="s", utc=True, errors="coerce") if expiration_ts else pd.NaT
        dte = max(int((expiration.tz_convert(None) - pd.Timestamp.utcnow().tz_localize(None)).days), 0) if pd.notna(expiration) else 0
        iv = float(item.get("impliedVolatility") or 0.0)
        delta = self._estimate_delta(option_type, strike, underlying_price, iv, dte)
        intrinsic = max(0.0, underlying_price - strike) if option_type == "call" else max(0.0, strike - underlying_price)
        spread = max(ask - bid, 0.0)
        return {
            "contract_symbol": item.get("contractSymbol", ""),
            "symbol": symbol,
            "option_type": option_type,
            "expiration": expiration.date().isoformat() if pd.notna(expiration) else "",
            "dte": dte,
            "strike": strike,
            "bid": bid,
            "ask": ask,
            "mid": mid,
            "spread": spread,
            "spread_pct": spread / max(mid, 0.01),
            "volume": int(item.get("volume") or 0),
            "open_interest": int(item.get("openInterest") or 0),
            "implied_volatility": iv,
            "delta": delta,
            "theta": -max(mid, 0.01) / max(dte, 1) * 0.35,
            "vega": max(underlying_price * 0.01 * (dte / 365) ** 0.5, 0.01),
            "intrinsic_value": intrinsic,
            "extrinsic_value": max(mid - intrinsic, 0.0),
            "moneyness": strike / max(underlying_price, 0.01),
            "underlying_price": underlying_price,
        }

    def _estimate_delta(self, option_type: str, strike: float, underlying_price: float, iv: float, dte: int) -> float:
        width = max(underlying_price * max(iv, 0.20) * max((dte / 365) ** 0.5, 0.18), underlying_price * 0.04)
        raw = 0.5 + (underlying_price - strike) / (2.5 * width)
        call_delta = min(0.95, max(0.05, raw))
        return call_delta if option_type == "call" else call_delta - 1.0

    def _write_option_cache(self, frame: pd.DataFrame, symbol: str) -> None:
        if frame.empty:
            return
        csv_path, metadata_path = self._option_cache_paths(symbol)
        ensure_dir(csv_path.parent)
        frame.to_csv(csv_path, index=False)
        metadata = {
            "symbol": symbol,
            "source": frame.attrs.get("source", "Yahoo Finance options API demo connector"),
            "cached_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "rows": len(frame),
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    def _read_option_cache(self, symbol: str) -> pd.DataFrame | None:
        csv_path, metadata_path = self._option_cache_paths(symbol)
        if not csv_path.exists():
            return None
        frame = pd.read_csv(csv_path)
        required = {"symbol", "option_type", "expiration", "dte", "strike", "bid", "ask", "mid", "spread_pct"}
        if frame.empty or not required.issubset(frame.columns):
            return None
        metadata = {}
        if metadata_path.exists():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            except Exception:
                metadata = {}
        source = f"cached CSV from {metadata.get('source', 'Yahoo Finance options API demo connector')}"
        return self._finalize_option_chain(frame, symbol, source, cache_used=True)

    def _synthetic_option_chain(self, symbol: str, underlying_price: float) -> pd.DataFrame:
        rows: list[dict[str, object]] = []
        price = max(float(underlying_price), 1.0)
        step = 1 if price < 50 else 2.5 if price < 150 else 5
        base = round(price / step) * step
        strikes = [round(base + step * offset, 2) for offset in range(-6, 7)]
        for dte in [14, 30, 45]:
            expiration = (pd.Timestamp.today().normalize() + pd.Timedelta(days=dte)).date().isoformat()
            iv = 0.24 + dte / 365 * 0.08
            for strike in strikes:
                for option_type in ["call", "put"]:
                    delta = self._estimate_delta(option_type, strike, price, iv, dte)
                    intrinsic = max(0.0, price - strike) if option_type == "call" else max(0.0, strike - price)
                    distance = abs(strike - price) / price
                    time_value = price * iv * (dte / 365) ** 0.5 * max(0.05, 0.18 - distance)
                    mid = max(intrinsic + time_value, 0.05)
                    spread = max(0.04, mid * (0.05 + min(distance, 0.10)))
                    rows.append(
                        {
                            "contract_symbol": f"{symbol}{expiration.replace('-', '')}{option_type[0].upper()}{int(strike * 1000):08d}",
                            "symbol": symbol,
                            "option_type": option_type,
                            "expiration": expiration,
                            "dte": dte,
                            "strike": strike,
                            "bid": max(mid - spread / 2, 0.01),
                            "ask": mid + spread / 2,
                            "mid": mid,
                            "spread": spread,
                            "spread_pct": spread / max(mid, 0.01),
                            "volume": max(0, int(600 * (1 - distance * 4))),
                            "open_interest": max(25, int(1500 * (1 - distance * 3))),
                            "implied_volatility": iv,
                            "delta": delta,
                            "theta": -mid / max(dte, 1) * 0.35,
                            "vega": max(price * 0.01 * (dte / 365) ** 0.5, 0.01),
                            "intrinsic_value": intrinsic,
                            "extrinsic_value": max(mid - intrinsic, 0.0),
                            "moneyness": strike / price,
                            "underlying_price": price,
                            "source": "synthetic educational option chain fallback",
                        }
                    )
        source = "synthetic educational option chain fallback"
        frame = pd.DataFrame(rows)
        frame.attrs["source"] = source
        frame.attrs["symbol"] = symbol
        frame.attrs["cache_used"] = False
        return self._finalize_option_chain(frame, symbol, source)

    def _finalize_option_chain(
        self,
        frame: pd.DataFrame,
        symbol: str,
        source: str,
        cache_used: bool = False,
    ) -> pd.DataFrame:
        numeric_columns = [
            "dte",
            "strike",
            "bid",
            "ask",
            "mid",
            "spread",
            "spread_pct",
            "volume",
            "open_interest",
            "implied_volatility",
            "delta",
            "theta",
            "vega",
            "intrinsic_value",
            "extrinsic_value",
            "moneyness",
            "underlying_price",
        ]
        for column in numeric_columns:
            if column in frame.columns:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame = frame.dropna(subset=["strike", "mid", "dte"])
        frame["symbol"] = symbol
        frame["source"] = source
        frame.attrs["source"] = source
        frame.attrs["symbol"] = symbol
        frame.attrs["cache_used"] = cache_used
        return frame.sort_values(["dte", "option_type", "strike"]).reset_index(drop=True)


class CommercialDataConnector(DataConnector):
    """Placeholder for a licensed commercial market-data provider.

    Commercial, professional, institutional, client-facing, or production users
    should implement this class or configure another connector that uses a
    properly licensed provider. Do not put real API keys in source control.
    """

    name = "commercial_provider"

    def __init__(self, provider_name: str = "", api_key: str = "", base_url: str = "") -> None:
        self.provider_name = provider_name
        self.api_key = api_key
        self.base_url = base_url

    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        raise NotImplementedError(
            "CommercialDataConnector is a placeholder. Configure a licensed "
            "market-data provider and return the required OHLCV schema."
        )

    def load_option_chain(self, symbol: str, underlying_price: float) -> pd.DataFrame:
        raise NotImplementedError(
            "CommercialDataConnector is a placeholder. Configure a licensed "
            "market-data provider and return the required option-chain schema."
        )


def get_data_connector(settings: AppSettings | None = None) -> DataConnector:
    active = settings or load_settings()
    connector_name = active.data_connector.strip().lower()
    if connector_name in {"demo_yahoo", "yahoo_demo", "yahoo"}:
        return YahooDemoConnector(cache_dir=active.market_data_cache_dir)
    if connector_name in {"commercial_provider", "commercial"}:
        return CommercialDataConnector(
            provider_name=active.commercial_provider_name,
            api_key=active.commercial_provider_api_key,
            base_url=active.commercial_provider_base_url,
        )
    raise ValueError(f"Unknown DATA_CONNECTOR value: {active.data_connector}")
