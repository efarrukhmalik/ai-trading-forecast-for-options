from __future__ import annotations

import numpy as np
import pandas as pd


def build_baseline_forecast(frame: pd.DataFrame, steps: int = 24) -> pd.DataFrame:
    close = frame["close"].dropna()
    if len(close) < 10:
        raise ValueError("Not enough close data for a baseline scenario forecast.")
    returns = close.pct_change().dropna().tail(80)
    drift = float(returns.mean()) if not returns.empty else 0.0
    vol = float(returns.std()) if not returns.empty else 0.0
    last = float(close.iloc[-1])
    x = np.arange(1, steps + 1)
    median = last * np.cumprod(np.full(steps, 1 + drift))
    band = last * max(vol, 0.002) * np.sqrt(x)
    forecast = pd.DataFrame(
        {
            "step": x,
            "median": median,
            "low": median - band,
            "high": median + band,
        }
    )
    forecast["direction"] = forecast_direction(last, float(forecast["median"].iloc[-1]))
    return forecast


def forecast_direction(start: float, end: float) -> str:
    change = (end - start) / max(abs(start), 1e-9)
    if change > 0.004:
        return "up"
    if change < -0.004:
        return "down"
    return "sideways"
