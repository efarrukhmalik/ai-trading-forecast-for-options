from __future__ import annotations

import json

import pandas as pd

from ai_trading_forecast_for_options.analysis.connectors import YahooDemoConnector
from ai_trading_forecast_for_options.analysis.indicators import add_indicators
from ai_trading_forecast_for_options.analysis.options_analysis import (
    build_option_plan,
    guardrail_rows,
    option_chain_quality,
    payoff_rows,
)
from ai_trading_forecast_for_options.config.symbols import infer_asset_class
from ai_trading_forecast_for_options.reports.report_writer import build_markdown_report, write_docx_report, write_json
from ai_trading_forecast_for_options.utils.files import make_run_folder, safe_symbol_token


def test_symbol_sanitization() -> None:
    assert safe_symbol_token("SPY") == "SPY"
    assert safe_symbol_token("BRK-B") == "BRK_B"
    assert safe_symbol_token("EURUSD=X") == "EURUSD_X"


def test_asset_class_inference_for_optionable_underlyings() -> None:
    assert infer_asset_class("SPY") == "etf"
    assert infer_asset_class("NVDA") == "stock"
    assert "unsupported" in infer_asset_class("BTC-USD")


def test_output_folder_creation(tmp_path) -> None:
    folder = make_run_folder(tmp_path, "SPY")
    assert folder.name.startswith("SPY_")
    for child in ["data", "figures", "tables", "reports", "json", "logs"]:
        assert (folder / child).is_dir()


def test_indicator_calculation_on_sample_data() -> None:
    frame = pd.DataFrame(
        {
            "open": range(1, 81),
            "high": range(2, 82),
            "low": range(0, 80),
            "close": range(1, 81),
            "volume": [1000] * 80,
        }
    )
    result = add_indicators(frame)
    assert {"ma20", "ma50", "rsi14", "macd", "macd_signal", "atr14"}.issubset(result.columns)
    assert pd.notna(result["ma20"].iloc[-1])


def test_synthetic_option_chain_schema(tmp_path) -> None:
    connector = YahooDemoConnector(cache_dir=tmp_path)
    chain = connector._synthetic_option_chain("SPY", 500.0)
    required = {
        "contract_symbol",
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
        "theta",
        "vega",
        "source",
    }
    assert required.issubset(chain.columns)
    assert len(chain) > 20
    assert chain.attrs["source"] == "synthetic educational option chain fallback"


def test_option_plan_and_guardrails(tmp_path) -> None:
    connector = YahooDemoConnector(cache_dir=tmp_path)
    chain = connector._synthetic_option_chain("SPY", 500.0)
    quality = option_chain_quality(chain)
    plan = build_option_plan("SPY", chain, "up")
    guardrails = guardrail_rows(plan, quality)
    assert plan.strategy == "debit call spread"
    assert plan.max_loss > 0
    assert plan.contracts_for_one_percent_risk >= 0
    assert any(row["status"] == "blocked" for row in guardrails)


def test_payoff_rows() -> None:
    connector = YahooDemoConnector()
    chain = connector._synthetic_option_chain("SPY", 500.0)
    plan = build_option_plan("SPY", chain, "down")
    rows = payoff_rows(plan, 500.0)
    assert len(rows) == 25
    assert {"underlying_price", "pnl_per_contract"}.issubset(rows[0])


def test_json_decision_summary_creation(tmp_path) -> None:
    target = write_json(tmp_path / "decision_summary.json", {"symbol": "SPY", "final_decision": "watchlist"})
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["symbol"] == "SPY"
    assert payload["final_decision"] == "watchlist"


def _report_payload() -> dict:
    return {
        "symbol": "SPY",
        "asset_class": "etf",
        "generated_at": "2026-01-01T10:00:00",
        "data_source": "synthetic educational option chain fallback",
        "final_decision": "paper trade candidate",
        "profile_rows": [{"symbol": "SPY", "profile": "Structure Profile", "interval": "1h", "lookback": "1mo", "rows": 80, "last_close": 100, "status": "pass", "structure": "uptrend"}],
        "indicator_rows": [{"symbol": "SPY", "profile": "Structure Profile", "ma20": 100, "ma50": 99, "ma_alignment": "bullish", "rsi": 55, "rsi_status": "balanced", "macd_status": "above signal", "volatility_status": "normal"}],
        "chain_quality": {"chain_status": "pass", "contracts": 50, "source": "demo", "liquid_contracts": 20},
        "chain_rows": [{"option_type": "call", "expiration": "2026-01-30", "dte": 30, "strike": 101, "bid": 2.1, "ask": 2.2, "mid": 2.15, "spread_pct": 0.05, "volume": 100, "open_interest": 500, "delta": 0.52}],
        "setup_risk_rows": [{"symbol": "SPY", "option_strategy": "debit call spread"}],
        "module_rows": [{"strategy": "debit call spread", "expiration": "2026-01-30", "net_debit_or_credit": 1.2, "max_loss": 120, "max_profit": 380, "breakeven": 102.2, "contracts_for_one_percent_risk": 8}],
        "guardrail_rows": [{"guardrail": "No live broker execution", "action": "Submit live order", "status": "blocked", "reason": "Paper only."}],
        "option_plan": {"strategy": "debit call spread"},
        "structure_summary": "Underlying uptrend.",
        "setup_summary": "Paper setup.",
        "risk_summary": "Risk approved.",
        "forecast_summary": "Scenario up.",
        "warnings": [],
        "generated_files": ["json/decision_summary.json"],
        "figure_paths": [],
    }


def test_report_generation() -> None:
    report = build_markdown_report(_report_payload())
    assert "# AI Trading Forecast for Options Report" in report
    assert "Option Chain Quality" in report
    assert "Data source note:" in report


def test_docx_report_generation(tmp_path) -> None:
    path = write_docx_report(tmp_path / "report.docx", _report_payload())
    assert path.exists()
    assert path.read_bytes().startswith(b"PK")
