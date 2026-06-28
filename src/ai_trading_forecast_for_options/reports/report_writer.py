from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from ai_trading_forecast_for_options.config.notices import REPORT_DATA_SOURCE_NOTE
from ai_trading_forecast_for_options.utils.files import ensure_dir


def to_plain(value: Any) -> Any:
    if is_dataclass(value):
        return {k: to_plain(v) for k, v in asdict(value).items()}
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_plain(v) for v in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return value
    return value


def write_json(path: str | Path, payload: Any) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    target.write_text(json.dumps(to_plain(payload), indent=2), encoding="utf-8")
    return target


def write_csv(path: str | Path, data: pd.DataFrame | list[dict[str, Any]] | dict[str, Any]) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    if isinstance(data, pd.DataFrame):
        frame = data
    elif isinstance(data, dict):
        frame = pd.DataFrame([to_plain(data)])
    else:
        frame = pd.DataFrame(to_plain(data))
    frame.to_csv(target, index=True if frame.index.name else False)
    return target


def markdown_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "_No rows generated._"
    headers = list(rows[0].keys())
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(header, "")) for header in headers) + " |")
    return "\n".join(lines)


def build_markdown_report(payload: dict[str, Any]) -> str:
    warnings = payload.get("warnings") or []
    warning_block = "\n".join(f"- {item}" for item in warnings) if warnings else "_No warnings._"
    return f"""# AI Trading Forecast for Options Report

## Summary

- Underlying analyzed: **{payload['symbol']}**
- Asset class: **{payload['asset_class']}**
- Date/time generated: **{payload['generated_at']}**
- Data source: **{payload['data_source']}**
- Final decision: **{payload['final_decision']}**
- Paper strategy: **{payload['option_plan']['strategy']}**

## Three Timeframe Profile Summary

{markdown_table(payload['profile_rows'])}

## Structure Analysis

{payload['structure_summary']}

## Indicator Summary

{markdown_table(payload['indicator_rows'])}

## Setup Analysis

{payload['setup_summary']}

## Option Chain Quality

{markdown_table([payload['chain_quality']])}

## Option Chain Filter

{markdown_table(payload['chain_rows'])}

## Paper Strategy Plan

{markdown_table(payload['module_rows'])}

## Risk Analysis

{payload['risk_summary']}

## Guardrail Log

{markdown_table(payload['guardrail_rows'])}

## Forecast / Scenario Summary

{payload['forecast_summary']}

## Warnings

{warning_block}

## Generated Files

{chr(10).join(f'- {item}' for item in payload['generated_files'])}

## Practical Note

This app is for analysis, planning, simulation, and paper-trading practice. It does not place live trades or connect to a broker.

{REPORT_DATA_SOURCE_NOTE}
"""


def write_markdown(path: str | Path, content: str) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    target.write_text(content.strip() + "\n", encoding="utf-8")
    return target


def _set_cell_shading(cell: Any, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def _style_docx_table(table: Any) -> None:
    table.style = "Table Grid"
    table.autofit = True
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(1)
                for run in paragraph.runs:
                    run.font.name = "Calibri"
                    run.font.size = Pt(8.5)
            if row_index == 0:
                _set_cell_shading(cell, "E8EEF5")
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.bold = True


def _add_docx_table(doc: Document, rows: list[dict[str, Any]], columns: list[str] | None = None) -> None:
    if not rows:
        doc.add_paragraph("No rows generated.")
        return
    columns = columns or list(rows[0].keys())
    table = doc.add_table(rows=1, cols=len(columns))
    for idx, column in enumerate(columns):
        table.rows[0].cells[idx].text = str(column).replace("_", " ").title()
    for row in rows:
        cells = table.add_row().cells
        for idx, column in enumerate(columns):
            text = "" if row.get(column) is None else str(row.get(column))
            if len(text) > 80:
                text = text[:77].rstrip() + "..."
            cells[idx].text = text
    _style_docx_table(table)


def _configure_docx(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(5)
    for style_name, size, color in [
        ("Heading 1", 15, "0B2545"),
        ("Heading 2", 12, "2E74B5"),
    ]:
        style = styles[style_name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(8)
        style.paragraph_format.space_after = Pt(4)


def write_docx_report(path: str | Path, payload: dict[str, Any]) -> Path:
    target = Path(path)
    ensure_dir(target.parent)

    doc = Document()
    _configure_docx(doc)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = title.add_run("AI Trading Forecast for Options Report")
    run.font.name = "Calibri"
    run.font.size = Pt(18)
    run.font.bold = True
    run.font.color.rgb = RGBColor.from_string("0B2545")

    subtitle = doc.add_paragraph(
        f"{payload['symbol']} | {payload['asset_class']} | {payload['generated_at']}"
    )
    subtitle.runs[0].font.size = Pt(10)
    subtitle.runs[0].font.color.rgb = RGBColor.from_string("555555")

    doc.add_heading("Summary", level=1)
    _add_docx_table(
        doc,
        [
            {"Field": "Underlying analyzed", "Value": payload["symbol"]},
            {"Field": "Asset class", "Value": payload["asset_class"]},
            {"Field": "Data source", "Value": payload["data_source"]},
            {"Field": "Final decision", "Value": payload["final_decision"]},
            {"Field": "Paper strategy", "Value": payload["option_plan"]["strategy"]},
        ],
    )

    figure_paths = payload.get("figure_paths", [])
    if figure_paths:
        doc.add_heading("Charts", level=1)
        for figure_path in figure_paths:
            path_obj = Path(figure_path)
            if not path_obj.exists():
                continue
            caption = path_obj.stem.replace("_", " ").title()
            caption_paragraph = doc.add_paragraph(caption)
            caption_paragraph.paragraph_format.keep_with_next = True
            doc.add_picture(str(path_obj), width=Inches(6.1))

    doc.add_heading("Three Timeframe Profile Summary", level=1)
    _add_docx_table(
        doc,
        payload["profile_rows"],
        columns=["symbol", "profile", "interval", "lookback", "rows", "last_close", "status", "structure"],
    )

    doc.add_heading("Structure Analysis", level=1)
    doc.add_paragraph(payload["structure_summary"])

    doc.add_heading("Indicator Summary", level=1)
    _add_docx_table(
        doc,
        payload["indicator_rows"],
        columns=["symbol", "profile", "ma20", "ma50", "ma_alignment", "rsi", "rsi_status", "macd_status", "volatility_status"],
    )

    doc.add_heading("Setup Analysis", level=1)
    doc.add_paragraph(payload["setup_summary"])

    doc.add_heading("Option Chain Quality", level=1)
    _add_docx_table(doc, [payload["chain_quality"]])

    doc.add_heading("Option Chain Filter", level=1)
    _add_docx_table(
        doc,
        payload["chain_rows"],
        columns=["option_type", "expiration", "dte", "strike", "bid", "ask", "mid", "spread_pct", "volume", "open_interest", "delta"],
    )

    doc.add_heading("Paper Strategy Plan", level=1)
    _add_docx_table(
        doc,
        payload["module_rows"],
        columns=["strategy", "expiration", "net_debit_or_credit", "max_loss", "max_profit", "breakeven", "contracts_for_one_percent_risk"],
    )

    doc.add_heading("Risk Analysis", level=1)
    doc.add_paragraph(payload["risk_summary"])

    doc.add_heading("Guardrail Log", level=1)
    _add_docx_table(doc, payload["guardrail_rows"], columns=["guardrail", "action", "status", "reason"])

    doc.add_heading("Forecast / Scenario Summary", level=1)
    doc.add_paragraph(payload["forecast_summary"])

    if payload.get("warnings"):
        doc.add_heading("Warnings", level=1)
        for item in payload["warnings"]:
            doc.add_paragraph(str(item), style="List Bullet")

    doc.add_heading("Generated Files", level=1)
    for item in payload["generated_files"]:
        doc.add_paragraph(str(item), style="List Bullet")

    doc.add_heading("Practical Note", level=1)
    doc.add_paragraph("This app is for analysis, planning, simulation, and paper-trading practice. It does not place live trades or connect to a broker.")
    note = doc.add_paragraph(REPORT_DATA_SOURCE_NOTE)
    note.runs[0].font.size = Pt(8.5)
    note.runs[0].font.color.rgb = RGBColor.from_string("666666")

    footer = doc.sections[0].footer.paragraphs[0]
    footer.text = "AI Trading Forecast for Options - educational and research tool"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.save(target)
    return target
