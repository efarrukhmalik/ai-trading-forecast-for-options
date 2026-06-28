from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DataQualityReport:
    symbol: str
    profile: str
    source: str
    row_count: int
    last_timestamp: str
    last_close: float | None
    status: str
    notes: list[str] = field(default_factory=list)


@dataclass
class StructureReport:
    symbol: str
    profile: str
    classification: str
    direction: str
    ma_slope: float
    atr_percent: float
    range_percent: float
    score: int
    notes: list[str] = field(default_factory=list)


@dataclass
class RiskResult:
    symbol: str
    asset_class: str
    example_account_size: float
    example_risk_percent: float
    example_entry: float
    example_stop: float
    example_target: float
    risk_dollars: float
    risk_per_unit: float
    position_size: float
    reward_risk: float | None
    final_risk_status: str
    notes: list[str] = field(default_factory=list)


@dataclass
class SetupScore:
    symbol: str
    setup_type: str
    setup_score: int
    setup_status: str
    components: dict[str, int]
    notes: list[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    symbol: str
    safe_symbol: str
    asset_class: str
    output_dir: str
    generated_at: str
    data_source: str
    final_decision: str
    profile_rows: list[dict[str, Any]]
    indicator_rows: list[dict[str, Any]]
    setup_risk_rows: list[dict[str, Any]]
    module_rows: list[dict[str, Any]]
    decision_summary: dict[str, Any]
    generated_files: list[str]
    report_path: str
    docx_report_path: str = ""
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
