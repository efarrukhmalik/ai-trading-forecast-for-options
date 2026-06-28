from __future__ import annotations

from ai_trading_forecast_for_options.analysis.models import RiskResult


def calculate_risk(
    symbol: str,
    asset_class: str,
    entry: float,
    stop: float,
    target: float,
    account_size: float = 100_000.0,
    risk_percent: float = 1.0,
    max_daily_loss_percent: float = 3.0,
) -> RiskResult:
    notes: list[str] = []
    risk_dollars = max(account_size * (risk_percent / 100), 0.0)
    risk_per_unit = abs(entry - stop)
    if account_size <= 0 or risk_percent <= 0:
        return RiskResult(symbol, asset_class, account_size, risk_percent, entry, stop, target, 0, 0, 0, None, "blocked by risk", ["Account size and risk percent must be positive."])
    if risk_per_unit <= 0:
        return RiskResult(symbol, asset_class, account_size, risk_percent, entry, stop, target, round(risk_dollars, 2), 0, 0, None, "invalid stop", ["Entry and stop cannot be the same price."])

    size = risk_dollars / risk_per_unit
    if asset_class in {"stock", "etf"}:
        size = int(size)
    reward = abs(target - entry)
    reward_risk = round(reward / risk_per_unit, 2)
    daily_loss_exposure = risk_dollars / account_size * 100

    status = "approved"
    if size <= 0:
        status = "blocked by risk"
        notes.append("Calculated position size is zero.")
    elif daily_loss_exposure > max_daily_loss_percent:
        status = "reduce size"
        notes.append("Daily loss exposure is above the configured limit.")
    elif reward_risk < 1.5:
        status = "manual review"
        notes.append("Reward/risk is below the preferred planning threshold.")
    elif risk_percent > 2:
        status = "manual review"
        notes.append("Risk percent is above conservative beginner guidelines.")

    return RiskResult(
        symbol=symbol,
        asset_class=asset_class,
        example_account_size=account_size,
        example_risk_percent=risk_percent,
        example_entry=round(entry, 4),
        example_stop=round(stop, 4),
        example_target=round(target, 4),
        risk_dollars=round(risk_dollars, 2),
        risk_per_unit=round(risk_per_unit, 4),
        position_size=round(size, 4),
        reward_risk=reward_risk,
        final_risk_status=status,
        notes=notes or ["Risk calculation completed."],
    )
