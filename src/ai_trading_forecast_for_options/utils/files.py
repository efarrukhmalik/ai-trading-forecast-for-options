from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any


def safe_symbol_token(symbol: str) -> str:
    token = re.sub(r"[^A-Za-z0-9._-]+", "_", symbol.strip().upper())
    token = token.replace("=", "_").replace("-", "_")
    token = re.sub(r"_+", "_", token).strip("._-")
    return token or "SYMBOL"


def timestamp_token() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def ensure_dir(path: str | Path) -> Path:
    target = Path(path)
    target.mkdir(parents=True, exist_ok=True)
    return target


def make_run_folder(output_root: str | Path, symbol: str) -> Path:
    folder = Path(output_root) / f"{safe_symbol_token(symbol)}_{timestamp_token()}"
    for child in ["data", "figures", "tables", "reports", "json", "logs"]:
        ensure_dir(folder / child)
    return folder


def relative_files(root: str | Path) -> list[str]:
    base = Path(root)
    return sorted(str(path.relative_to(base)).replace("\\", "/") for path in base.rglob("*") if path.is_file())


def compact_value(value: Any, digits: int = 4) -> Any:
    if isinstance(value, float):
        return round(value, digits)
    return value
