from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd


@dataclass
class OptionPlan:
    symbol: str
    strategy: str
    direction: str
    expiration: str
    long_leg: dict[str, Any]
    short_leg: dict[str, Any] | None
    net_debit_or_credit: float
    max_loss: float
    max_profit: float | None
    breakeven: float | None
    contracts_for_one_percent_risk: int
    liquidity_status: str
    risk_status: str
    final_decision: str
    notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def option_chain_quality(chain: pd.DataFrame) -> dict[str, Any]:
    if chain.empty:
        return {
            "chain_status": "blocked",
            "contracts": 0,
            "source": "none",
            "liquid_contracts": 0,
            "notes": "No option chain rows were available.",
        }
    liquid = chain[(chain["spread_pct"] <= 0.20) & ((chain["volume"] >= 25) | (chain["open_interest"] >= 100))]
    status = "pass" if len(liquid) >= 12 else "manual review" if len(liquid) >= 4 else "blocked"
    return {
        "chain_status": status,
        "contracts": int(len(chain)),
        "source": chain.attrs.get("source", chain["source"].iloc[0] if "source" in chain else "unknown"),
        "liquid_contracts": int(len(liquid)),
        "expirations": int(chain["expiration"].nunique()) if "expiration" in chain else 0,
        "median_spread_pct": round(float(chain["spread_pct"].median()), 4),
        "notes": "Liquidity screen uses spread percent plus volume/open-interest thresholds.",
    }


def filtered_chain_rows(chain: pd.DataFrame, limit: int = 16) -> list[dict[str, Any]]:
    if chain.empty:
        return []
    frame = chain.copy()
    frame["delta_abs"] = frame["delta"].abs()
    frame["liquidity_rank"] = (
        frame["spread_pct"].rank(method="first", ascending=True)
        + frame["volume"].rank(method="first", ascending=False) * 0.35
        + frame["open_interest"].rank(method="first", ascending=False) * 0.35
    )
    selected = frame.sort_values(["liquidity_rank", "dte", "delta_abs"]).head(limit)
    columns = [
        "symbol",
        "option_type",
        "expiration",
        "dte",
        "strike",
        "bid",
        "ask",
        "mid",
        "spread_pct",
        "volume",
        "open_interest",
        "implied_volatility",
        "delta",
    ]
    return [_compact_record(row) for row in selected[columns].to_dict("records")]


def choose_strategy_direction(forecast_direction: str, structure_direction: str) -> str:
    if forecast_direction == "up" and structure_direction in {"up", "flat", "uncertain"}:
        return "up"
    if forecast_direction == "down" and structure_direction in {"down", "flat", "uncertain"}:
        return "down"
    if structure_direction == "up":
        return "up"
    if structure_direction == "down":
        return "down"
    return "sideways"


def build_option_plan(
    symbol: str,
    chain: pd.DataFrame,
    direction: str,
    account_size: float = 100_000.0,
    risk_percent: float = 1.0,
) -> OptionPlan:
    if chain.empty:
        return _blocked_plan(symbol, direction, "No option chain rows available.")
    if direction == "down":
        return _debit_spread(symbol, chain, "put", account_size, risk_percent)
    if direction == "up":
        return _debit_spread(symbol, chain, "call", account_size, risk_percent)
    return _range_watchlist(symbol, chain, account_size, risk_percent)


def payoff_rows(plan: OptionPlan, underlying_price: float) -> list[dict[str, Any]]:
    if not plan.long_leg:
        return []
    long_strike = float(plan.long_leg["strike"])
    short_strike = float(plan.short_leg["strike"]) if plan.short_leg else None
    option_type = str(plan.long_leg["option_type"])
    net = float(plan.net_debit_or_credit)
    low = underlying_price * 0.88
    high = underlying_price * 1.12
    prices = [low + (high - low) * idx / 24 for idx in range(25)]
    rows = []
    for price in prices:
        if option_type == "call":
            long_value = max(price - long_strike, 0)
            short_value = max(price - short_strike, 0) if short_strike is not None else 0
            pnl = (long_value - short_value - net) * 100
        else:
            long_value = max(long_strike - price, 0)
            short_value = max(short_strike - price, 0) if short_strike is not None else 0
            pnl = (long_value - short_value - net) * 100
        rows.append({"underlying_price": round(price, 2), "pnl_per_contract": round(pnl, 2)})
    return rows


def guardrail_rows(plan: OptionPlan, chain_quality: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [
        {
            "guardrail": "No live broker execution",
            "action": "Submit live order",
            "status": "blocked",
            "reason": "The app is educational and paper-trading only.",
        },
        {
            "guardrail": "Liquidity filter",
            "action": "Use wide-spread contract",
            "status": "blocked" if chain_quality.get("chain_status") == "blocked" else "review",
            "reason": "Spread percent and open-interest checks must pass before paper planning.",
        },
    ]
    if plan.risk_status != "approved":
        rows.append(
            {
                "guardrail": "Risk engine",
                "action": "Increase contracts",
                "status": "blocked",
                "reason": "Contract count is capped by max-loss and account-risk settings.",
            }
        )
    return rows


def _debit_spread(symbol: str, chain: pd.DataFrame, option_type: str, account_size: float, risk_percent: float) -> OptionPlan:
    frame = _eligible_expiration(chain, option_type)
    if frame.empty:
        return _blocked_plan(symbol, "up" if option_type == "call" else "down", f"No eligible {option_type} contracts passed the filter.")
    if option_type == "call":
        long_candidates = frame[(frame["delta"] >= 0.35) & (frame["delta"] <= 0.65)].sort_values(["spread_pct", "dte"])
        long_leg = long_candidates.iloc[0] if not long_candidates.empty else frame.iloc[(frame["delta"] - 0.50).abs().argsort().iloc[0]]
        shorts = frame[frame["strike"] > long_leg["strike"]].sort_values("strike")
        strategy = "debit call spread"
        direction = "up"
        breakeven_fn = lambda long_strike, net: long_strike + net
    else:
        long_candidates = frame[(frame["delta"] <= -0.35) & (frame["delta"] >= -0.65)].sort_values(["spread_pct", "dte"])
        long_leg = long_candidates.iloc[0] if not long_candidates.empty else frame.iloc[(frame["delta"].abs() - 0.50).abs().argsort().iloc[0]]
        shorts = frame[frame["strike"] < long_leg["strike"]].sort_values("strike", ascending=False)
        strategy = "debit put spread"
        direction = "down"
        breakeven_fn = lambda long_strike, net: long_strike - net
    if shorts.empty:
        return _blocked_plan(symbol, direction, "No short leg was available to define spread risk.")
    short_leg = shorts.iloc[0]
    net_debit = max(float(long_leg["ask"]) - float(short_leg["bid"]), 0.01)
    width = abs(float(short_leg["strike"]) - float(long_leg["strike"]))
    max_profit = max(width - net_debit, 0.0) * 100
    max_loss = net_debit * 100
    risk_budget = account_size * risk_percent / 100
    contracts = int(risk_budget // max(max_loss, 1))
    liquidity_status = _liquidity_status(pd.DataFrame([long_leg, short_leg]))
    risk_status = "approved" if contracts >= 1 and liquidity_status != "blocked" else "blocked"
    final_decision = "paper trade candidate" if risk_status == "approved" else "blocked"
    notes = [
        "Debit spread caps example max loss at the net debit paid.",
        "Contract count is a paper-planning estimate based on one-percent account risk.",
    ]
    if liquidity_status != "approved":
        notes.append("Liquidity requires review before paper planning.")
    return OptionPlan(
        symbol=symbol,
        strategy=strategy,
        direction=direction,
        expiration=str(long_leg["expiration"]),
        long_leg=_compact_record(long_leg.to_dict()),
        short_leg=_compact_record(short_leg.to_dict()),
        net_debit_or_credit=round(net_debit, 2),
        max_loss=round(max_loss, 2),
        max_profit=round(max_profit, 2),
        breakeven=round(float(breakeven_fn(float(long_leg["strike"]), net_debit)), 2),
        contracts_for_one_percent_risk=max(contracts, 0),
        liquidity_status=liquidity_status,
        risk_status=risk_status,
        final_decision=final_decision,
        notes=notes,
    )


def _range_watchlist(symbol: str, chain: pd.DataFrame, account_size: float, risk_percent: float) -> OptionPlan:
    frame = chain[(chain["dte"] >= 21) & (chain["dte"] <= 50)].copy()
    if frame.empty:
        frame = chain.copy()
    puts = frame[frame["option_type"] == "put"].copy()
    calls = frame[frame["option_type"] == "call"].copy()
    if puts.empty or calls.empty:
        return _blocked_plan(symbol, "sideways", "Range strategy needs both call and put contracts.")
    put_leg = puts.iloc[(puts["delta"].abs() - 0.25).abs().argsort().iloc[0]]
    call_leg = calls.iloc[(calls["delta"].abs() - 0.25).abs().argsort().iloc[0]]
    max_loss = max(float(put_leg["ask"]), float(call_leg["ask"])) * 100
    risk_budget = account_size * risk_percent / 100
    contracts = int(risk_budget // max(max_loss, 1))
    liquidity_status = _liquidity_status(pd.DataFrame([put_leg, call_leg]))
    risk_status = "manual review" if contracts >= 1 and liquidity_status != "blocked" else "blocked"
    return OptionPlan(
        symbol=symbol,
        strategy="range premium watchlist",
        direction="sideways",
        expiration=str(put_leg["expiration"]),
        long_leg=_compact_record(put_leg.to_dict()),
        short_leg=_compact_record(call_leg.to_dict()),
        net_debit_or_credit=round(float(put_leg["ask"]) + float(call_leg["ask"]), 2),
        max_loss=round(max_loss, 2),
        max_profit=None,
        breakeven=None,
        contracts_for_one_percent_risk=max(contracts, 0),
        liquidity_status=liquidity_status,
        risk_status=risk_status,
        final_decision="watchlist" if risk_status != "blocked" else "blocked",
        notes=["Sideways scenarios are shown as a watchlist item, not an auto-trade instruction."],
    )


def _eligible_expiration(chain: pd.DataFrame, option_type: str) -> pd.DataFrame:
    frame = chain[(chain["option_type"] == option_type) & (chain["dte"] >= 21) & (chain["dte"] <= 50)].copy()
    if frame.empty:
        frame = chain[chain["option_type"] == option_type].copy()
    if frame.empty:
        return frame
    frame = frame[(frame["mid"] > 0) & (frame["ask"] > 0)]
    if frame.empty:
        return frame
    best_dte = frame.assign(dte_distance=(frame["dte"] - 30).abs()).sort_values("dte_distance").iloc[0]["dte"]
    return frame[frame["dte"] == best_dte].copy()


def _liquidity_status(legs: pd.DataFrame) -> str:
    if legs.empty:
        return "blocked"
    if bool((legs["spread_pct"] > 0.35).any()):
        return "blocked"
    if bool((legs["spread_pct"] > 0.20).any()):
        return "manual review"
    if bool(((legs["volume"] < 10) & (legs["open_interest"] < 50)).any()):
        return "manual review"
    return "approved"


def _blocked_plan(symbol: str, direction: str, reason: str) -> OptionPlan:
    return OptionPlan(
        symbol=symbol,
        strategy="blocked",
        direction=direction,
        expiration="",
        long_leg={},
        short_leg=None,
        net_debit_or_credit=0.0,
        max_loss=0.0,
        max_profit=None,
        breakeven=None,
        contracts_for_one_percent_risk=0,
        liquidity_status="blocked",
        risk_status="blocked",
        final_decision="blocked",
        notes=[reason],
    )


def _compact_record(row: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in row.items():
        if hasattr(value, "item"):
            value = value.item()
        if isinstance(value, float):
            result[key] = round(value, 4)
        else:
            result[key] = value
    return result
