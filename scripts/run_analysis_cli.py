from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1]
SRC = APP_ROOT / "src"
sys.path.insert(0, str(SRC))
os.environ.setdefault("MPLCONFIGDIR", str(APP_ROOT / "outputs" / "_matplotlib_cache"))

from ai_trading_forecast_for_options.analysis.engine import run_full_analysis


def main() -> int:
    parser = argparse.ArgumentParser(description="Run AI Trading Forecast for Options analysis.")
    parser.add_argument("--symbol", required=True, help="Underlying symbol, for example SPY.")
    parser.add_argument("--output-root", default=str(APP_ROOT / "outputs"))
    parser.add_argument("--cache-dir", default=str(APP_ROOT / "data" / "market_cache"))
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()

    try:
        result = run_full_analysis(args.symbol, output_root=args.output_root, cache_dir=args.cache_dir)
        payload = {
            "ok": True,
            "symbol": result.symbol,
            "final_decision": result.final_decision,
            "output_dir": result.output_dir,
            "markdown_report_path": result.report_path,
            "docx_report_path": result.docx_report_path,
            "warnings": result.warnings,
        }
    except Exception as exc:
        payload = {
            "ok": False,
            "error": str(exc),
            "traceback": traceback.format_exc(),
        }

    text = json.dumps(payload, indent=2)
    print(text)
    if args.json_out:
        target = Path(args.json_out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
