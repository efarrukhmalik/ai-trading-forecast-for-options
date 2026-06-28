from __future__ import annotations

from ai_trading_forecast_for_options.analysis.models import RiskResult, SetupScore, StructureReport


def choose_setup_type(structure: StructureReport, execution: StructureReport) -> str:
    if structure.classification == "uptrend":
        return "pullback continuation"
    if structure.classification == "downtrend":
        return "failed rally or short continuation"
    if structure.classification == "range":
        return "range edge trade"
    if structure.classification == "volatility expansion":
        return "volatility expansion watch"
    if execution.classification in {"uptrend", "downtrend"}:
        return "intraday continuation"
    return "watchlist only"


def score_setup(
    symbol: str,
    setup_type: str,
    structure: StructureReport,
    execution: StructureReport,
    indicator_alignment: str,
    risk: RiskResult,
    event_status: str = "clear",
) -> SetupScore:
    components = {
        "structure_alignment": 0,
        "timeframe_alignment": 0,
        "indicator_support": 0,
        "volatility_quality": 0,
        "reward_risk": 0,
        "risk_control": 0,
        "event_status": 0,
    }
    notes: list[str] = []
    if structure.classification in {"uptrend", "downtrend", "range"}:
        components["structure_alignment"] = min(22, max(8, structure.score // 4))
    else:
        notes.append("Higher-timeframe structure is not clean.")

    if execution.direction == structure.direction and structure.direction in {"up", "down"}:
        components["timeframe_alignment"] = 16
    elif execution.direction in {"flat", "uncertain"}:
        components["timeframe_alignment"] = 7
    else:
        components["timeframe_alignment"] = 10

    if indicator_alignment in {"bullish", "bearish"} and (
        (indicator_alignment == "bullish" and structure.direction == "up")
        or (indicator_alignment == "bearish" and structure.direction == "down")
    ):
        components["indicator_support"] = 14
    elif indicator_alignment == "mixed":
        components["indicator_support"] = 7
    else:
        components["indicator_support"] = 4

    components["volatility_quality"] = 10 if structure.atr_percent < 0.04 else 4
    if risk.reward_risk and risk.reward_risk >= 2:
        components["reward_risk"] = 16
    elif risk.reward_risk and risk.reward_risk >= 1.5:
        components["reward_risk"] = 10
    else:
        notes.append("Reward/risk needs review.")
    if risk.final_risk_status == "approved":
        components["risk_control"] = 14
    elif risk.final_risk_status in {"manual review", "reduce size"}:
        components["risk_control"] = 6
        notes.append(f"Risk status is {risk.final_risk_status}.")
    else:
        notes.append(f"Risk engine blocks the setup: {risk.final_risk_status}.")
    components["event_status"] = 8 if event_status == "clear" else 0

    total = int(sum(components.values()))
    if risk.final_risk_status in {"blocked by risk", "invalid stop"}:
        status = "blocked by risk"
    elif total >= 80 and structure.direction == "up":
        status = "long candidate"
    elif total >= 80 and structure.direction == "down":
        status = "short candidate"
    elif total >= 64:
        status = "paper trade candidate"
    elif total >= 50:
        status = "watchlist"
    else:
        status = "no-trade"

    return SetupScore(
        symbol=symbol,
        setup_type=setup_type,
        setup_score=total,
        setup_status=status,
        components=components,
        notes=notes or ["Setup score generated from structure, indicators, risk, and event checks."],
    )
