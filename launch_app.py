from __future__ import annotations

import sys
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parent
APP_SOURCE = APP_ROOT / "src"
sys.path.insert(0, str(APP_SOURCE))

from ai_trading_forecast_for_options.app.main import main


if __name__ == "__main__":
    main()
