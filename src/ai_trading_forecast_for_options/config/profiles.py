from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TimeframeProfile:
    key: str
    label: str
    interval: str
    period: str
    yahoo_interval: str
    purpose: str


TIMEFRAME_PROFILES: dict[str, TimeframeProfile] = {
    "structure": TimeframeProfile(
        key="structure",
        label="Structure Profile",
        interval="1h",
        period="1mo",
        yahoo_interval="60m",
        purpose="Define the higher-timeframe regime and trend structure.",
    ),
    "setup": TimeframeProfile(
        key="setup",
        label="Setup Profile",
        interval="15m",
        period="5d",
        yahoo_interval="15m",
        purpose="Find the active setup, pullback, breakout, range, or no-trade condition.",
    ),
    "execution": TimeframeProfile(
        key="execution",
        label="Execution Profile",
        interval="5m",
        period="2d",
        yahoo_interval="5m",
        purpose="Refine timing, invalidation, and execution risk.",
    ),
}
