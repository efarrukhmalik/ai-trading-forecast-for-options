from __future__ import annotations

OPTIONABLE_SYMBOLS: list[str] = [
    "SPY",
    "QQQ",
    "IWM",
    "DIA",
    "AAPL",
    "MSFT",
    "NVDA",
    "TSLA",
    "AMD",
    "META",
    "AMZN",
    "NFLX",
    "GOOGL",
    "JPM",
    "XLE",
    "XLK",
    "XLF",
    "GLD",
    "TLT",
]

# Backward-compatible alias used by older tests/scripts.
BOOK_SYMBOLS = OPTIONABLE_SYMBOLS

SYMBOL_ASSET_CLASS: dict[str, str] = {
    "SPY": "etf",
    "QQQ": "etf",
    "IWM": "etf",
    "DIA": "etf",
    "XLE": "etf",
    "XLK": "etf",
    "XLF": "etf",
    "GLD": "etf",
    "TLT": "etf",
    "AAPL": "stock",
    "MSFT": "stock",
    "NVDA": "stock",
    "TSLA": "stock",
    "AMD": "stock",
    "META": "stock",
    "AMZN": "stock",
    "NFLX": "stock",
    "GOOGL": "stock",
    "JPM": "stock",
}

ETF_SYMBOLS = {"SPY", "QQQ", "IWM", "DIA", "XLE", "XLK", "XLF", "TLT", "GLD", "SLV"}


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def infer_asset_class(symbol: str) -> str:
    normalized = normalize_symbol(symbol)
    if normalized in SYMBOL_ASSET_CLASS:
        return SYMBOL_ASSET_CLASS[normalized]
    if normalized in ETF_SYMBOLS:
        return "etf"
    if normalized.endswith("-USD"):
        return "crypto underlying - options unsupported by default connector"
    if normalized.endswith("=X"):
        return "forex underlying - options unsupported by default connector"
    if normalized.endswith("=F"):
        return "futures underlying - options unsupported by default connector"
    return "stock"
