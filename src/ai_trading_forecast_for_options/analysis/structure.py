from __future__ import annotations

import numpy as np
import pandas as pd

from ai_trading_forecast_for_options.analysis.models import DataQualityReport, StructureReport


def validate_data(symbol: str, profile: str, frame: pd.DataFrame) -> DataQualityReport:
    notes: list[str] = []
    row_count = len(frame)
    status = "pass"
    if row_count < 30:
        status = "blocked"
        notes.append("Not enough rows for a reliable profile.")
    elif row_count < 60:
        status = "warning"
        notes.append("Row count is usable but thin.")
    duplicate_rows = int(frame.index.duplicated().sum()) if not frame.empty else 0
    if duplicate_rows:
        status = "warning"
        notes.append(f"{duplicate_rows} duplicate timestamps detected.")
    last_close = None if frame.empty else float(frame["close"].dropna().iloc[-1])
    last_timestamp = "" if frame.empty else frame.index[-1].isoformat()
    return DataQualityReport(
        symbol=symbol,
        profile=profile,
        source=str(frame.attrs.get("source", "unknown")),
        row_count=row_count,
        last_timestamp=last_timestamp,
        last_close=round(last_close, 4) if last_close is not None else None,
        status=status,
        notes=notes or ["Data profile completed."],
    )


def classify_structure(symbol: str, profile: str, frame: pd.DataFrame) -> StructureReport:
    if len(frame) < 30:
        return StructureReport(
            symbol=symbol,
            profile=profile,
            classification="no-trade structure",
            direction="uncertain",
            ma_slope=0.0,
            atr_percent=0.0,
            range_percent=0.0,
            score=0,
            notes=["Not enough candles for structure classification."],
        )
    close = frame["close"]
    ma20 = frame["ma20"].dropna()
    ma50 = frame["ma50"].dropna()
    if ma20.empty or ma50.empty:
        return StructureReport(symbol, profile, "manual review", "uncertain", 0.0, 0.0, 0.0, 20, ["Moving averages are incomplete."])
    slope = float((ma20.iloc[-1] - ma20.iloc[max(0, len(ma20) - 10)]) / max(abs(ma20.iloc[-1]), 1e-9))
    atr_value = float(frame["atr14"].dropna().iloc[-1]) if frame["atr14"].notna().any() else 0.0
    atr_percent = atr_value / max(float(close.iloc[-1]), 1e-9)
    recent = frame.tail(30)
    range_percent = float((recent["high"].max() - recent["low"].min()) / max(float(close.iloc[-1]), 1e-9))
    higher_lows = recent["low"].tail(10).min() > recent["low"].head(10).min()
    lower_highs = recent["high"].tail(10).max() < recent["high"].head(10).max()
    ma_bull = bool(ma20.iloc[-1] > ma50.iloc[-1])
    ma_bear = bool(ma20.iloc[-1] < ma50.iloc[-1])
    notes: list[str] = []

    if atr_percent > 0.04:
        classification = "volatility expansion"
        direction = "up" if slope > 0 else "down" if slope < 0 else "uncertain"
        score = 45
        notes.append("ATR is elevated relative to price.")
    elif slope > 0.002 and ma_bull and higher_lows:
        classification = "uptrend"
        direction = "up"
        score = 82
        notes.append("MA slope and recent lows support an uptrend read.")
    elif slope < -0.002 and ma_bear and lower_highs:
        classification = "downtrend"
        direction = "down"
        score = 82
        notes.append("MA slope and recent highs support a downtrend read.")
    elif range_percent < 0.028:
        classification = "range"
        direction = "flat"
        score = 58
        notes.append("Recent candles are compressed into a relatively narrow range.")
    elif abs(slope) < 0.0015:
        classification = "chop"
        direction = "uncertain"
        score = 35
        notes.append("MA slope is too flat for a clean directional read.")
    else:
        classification = "no-trade structure"
        direction = "uncertain"
        score = 25
        notes.append("Structure is mixed and needs manual review.")

    return StructureReport(
        symbol=symbol,
        profile=profile,
        classification=classification,
        direction=direction,
        ma_slope=round(slope, 6),
        atr_percent=round(atr_percent, 5),
        range_percent=round(range_percent, 5),
        score=int(np.clip(score, 0, 100)),
        notes=notes,
    )


def detect_support_resistance(frame: pd.DataFrame, max_zones: int = 3) -> pd.DataFrame:
    if len(frame) < 12:
        return pd.DataFrame(columns=["kind", "price", "touches"])
    rows: list[dict[str, object]] = []
    highs = frame["high"].to_numpy()
    lows = frame["low"].to_numpy()
    lookback = 3
    for idx in range(lookback, len(frame) - lookback):
        high_window = highs[idx - lookback : idx + lookback + 1]
        low_window = lows[idx - lookback : idx + lookback + 1]
        if highs[idx] == high_window.max():
            rows.append({"kind": "resistance", "price": float(highs[idx])})
        if lows[idx] == low_window.min():
            rows.append({"kind": "support", "price": float(lows[idx])})
    swings = pd.DataFrame(rows)
    if swings.empty:
        return pd.DataFrame(columns=["kind", "price", "touches"])
    tolerance = max(float((frame["high"] - frame["low"]).median()) * 1.5, 1e-9)
    zones: list[dict[str, object]] = []
    for kind in ["support", "resistance"]:
        clusters: list[list[float]] = []
        for price in sorted(swings.loc[swings["kind"] == kind, "price"].to_list()):
            if not clusters or abs(price - sum(clusters[-1]) / len(clusters[-1])) > tolerance:
                clusters.append([price])
            else:
                clusters[-1].append(price)
        for cluster in clusters:
            zones.append({"kind": kind, "price": round(sum(cluster) / len(cluster), 4), "touches": len(cluster)})
    return pd.DataFrame(zones).sort_values(["touches", "price"], ascending=[False, True]).head(max_zones * 2)


def fit_trend_channel(frame: pd.DataFrame, window: int = 80) -> dict[str, object]:
    close = frame["close"].dropna().tail(window)
    if len(close) < 5:
        return {"slope": 0.0, "direction": "flat", "color": "blue", "x": [], "mid": [], "upper": [], "lower": []}
    x = np.arange(len(close), dtype=float)
    slope, intercept = np.polyfit(x, close.to_numpy(dtype=float), 1)
    mid = intercept + slope * x
    residual = close.to_numpy(dtype=float) - mid
    width = float(np.nanstd(residual)) * 1.8 or float((close.max() - close.min()) * 0.15)
    direction = "up" if slope > 0 else "down" if slope < 0 else "flat"
    color = "green" if direction == "up" else "red" if direction == "down" else "blue"
    offset = len(frame) - len(close)
    return {
        "slope": float(slope),
        "direction": direction,
        "color": color,
        "x": (x + offset).tolist(),
        "mid": mid.tolist(),
        "upper": (mid + width).tolist(),
        "lower": (mid - width).tolist(),
    }
