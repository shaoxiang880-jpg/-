#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
from copy import copy
from pathlib import Path
from typing import Any

try:
    from openpyxl import load_workbook
    from openpyxl.cell.cell import MergedCell
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Protection
except ImportError as exc:
    raise SystemExit("缺少 openpyxl。请先安装 requirements.txt，或使用桌面 Agent 内置 Python 运行时。") from exc


REQUIRED_SHEETS = [
    "总结",
    "客户基础画像",
    "核心购车需求",
    "购车决策路径",
    "客户深层价值洞察",
    "展厅体验评分表",
    "议价过程全链路分析",
    "跟进策略及评级",
    "销售顾问动作缺失项",
]


def is_writable(cell: Any) -> bool:
    return not isinstance(cell, MergedCell)


def clone_style(cell: Any) -> dict[str, Any]:
    return {
        "font": copy(cell.font),
        "fill": copy(cell.fill),
        "border": copy(cell.border),
        "alignment": copy(cell.alignment),
        "number_format": cell.number_format,
        "protection": copy(cell.protection),
    }


def fallback_style() -> dict[str, Any]:
    return {
        "font": Font(name="微软雅黑", size=11),
        "fill": PatternFill(fill_type=None),
        "border": Border(),
        "alignment": Alignment(wrap_text=True, vertical="top"),
        "number_format": "General",
        "protection": Protection(),
    }


def with_font_name(font: Font, font_name: str) -> Font:
    new_font = copy(font)
    new_font.name = font_name
    return new_font


def apply_style(cell: Any, style: dict[str, Any], font_name: str) -> None:
    cell.font = with_font_name(style.get("font", fallback_style()["font"]), font_name)
    cell.fill = copy(style.get("fill", fallback_style()["fill"]))
    cell.border = copy(style.get("border", fallback_style()["border"]))
    cell.alignment = copy(style.get("alignment", fallback_style()["alignment"]))
    cell.number_format = style.get("number_format", "General")
    cell.protection = copy(style.get("protection", fallback_style()["protection"]))


def capture_styles(ws: Any) -> dict[str, dict[str, Any]]:
    def style_at(row: int, col: int = 1) -> dict[str, Any]:
        if ws.max_row >= row and ws.max_column >= col:
            return clone_style(ws.cell(row, col))
        return fallback_style()

    return {
        "title": style_at(1),
        "section": style_at(2),
        "header": style_at(3),
        "body_odd": style_at(4),
        "body_even": style_at(5),
    }


def unmerge_sheet(ws: Any) -> None:
    for merged_range in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(merged_range))


def row_kind(row_idx: int, values: list[Any], previous_was_section: bool) -> str:
    first = "" if not values or values[0] is None else str(values[0]).strip()
    has_content = any(value not in (None, "") for value in values)
    if row_idx == 1:
        return "title"
    if first.startswith("（") or first in {"评分汇总", "产品价值映射"}:
        return "section"
    if previous_was_section and has_content:
        return "header"
    if row_idx == 2 and has_content:
        return "header"
    return "body"


def estimate_row_height(row_idx: int, values: list[Any], kind: str) -> int:
    text_lengths = [len(str(value)) for value in values if value not in (None, "")]
    longest = max(text_lengths) if text_lengths else 0
    if row_idx == 1:
        return 30
    if kind in {"section", "header"}:
        return 28
    if longest > 260:
        return 120
    if longest > 180:
        return 96
    if longest > 120:
        return 74
    if longest > 70:
        return 54
    if longest > 35:
        return 38
    return 26


def set_row(ws: Any, row_idx: int, values: list[Any], styles: dict[str, dict[str, Any]], kind: str, font_name: str) -> None:
    max_col = max(ws.max_column, len(values), 1)
    style_key = kind if kind in {"title", "section", "header"} else ("body_even" if row_idx % 2 == 0 else "body_odd")

    for col_idx in range(1, max_col + 1):
        cell = ws.cell(row_idx, col_idx)
        if not is_writable(cell):
            continue
        cell.value = None
        apply_style(cell, styles[style_key], font_name)
        cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal=cell.alignment.horizontal)

    for col_idx, value in enumerate(values, start=1):
        cell = ws.cell(row_idx, col_idx)
        if not is_writable(cell):
            continue
        cell.value = value
        cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal=cell.alignment.horizontal)

    ws.row_dimensions[row_idx].height = estimate_row_height(row_idx, values, kind)


def merge_heading_row(ws: Any, row_idx: int) -> None:
    max_col = max(ws.max_column, 1)
    if max_col > 1:
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=max_col)
        ws.cell(row_idx, 1).alignment = Alignment(wrap_text=True, vertical="center")


def write_sheet(ws: Any, rows: list[list[Any]], font_name: str) -> None:
    styles = capture_styles(ws)
    unmerge_sheet(ws)
    previous_was_section = False
    for idx, row in enumerate(rows, start=1):
        row_values = list(row)
        kind = row_kind(idx, row_values, previous_was_section)
        set_row(ws, idx, row_values, styles, kind, font_name)
        single_note_row = bool(row_values and row_values[0] not in (None, "") and all(value in (None, "") for value in row_values[1:]))
        if kind in {"title", "section"} or (kind == "body" and single_note_row):
            merge_heading_row(ws, idx)
        previous_was_section = kind in {"title", "section"}

    for idx in range(len(rows) + 1, ws.max_row + 1):
        set_row(ws, idx, [], styles, "body", font_name)


def extract_sheets(payload: dict[str, Any]) -> dict[str, list[list[Any]]]:
    sheets = payload.get("sheets", payload)
    if not isinstance(sheets, dict):
        raise ValueError("JSON must contain a dict of sheets.")
    normalized: dict[str, list[list[Any]]] = {}
    for sheet_name, rows in sheets.items():
        if sheet_name == "metadata":
            continue
        if not isinstance(rows, list) or any(not isinstance(row, list) for row in rows):
            raise ValueError(f"Sheet {sheet_name} must be a two-dimensional array.")
        normalized[sheet_name] = rows
    return normalized


def main() -> int:
    parser = argparse.ArgumentParser(description="Fill a company Excel template with report rows JSON.")
    parser.add_argument("template", type=Path)
    parser.add_argument("report_json", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font", default="微软雅黑")
    parser.add_argument("--allow-partial", action="store_true", help="Allow JSON to omit some standard sheets.")
    args = parser.parse_args()

    if not args.template.exists():
        raise FileNotFoundError(args.template)
    if not args.report_json.exists():
        raise FileNotFoundError(args.report_json)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.template, args.output)

    payload = json.loads(args.report_json.read_text(encoding="utf-8"))
    rows_by_sheet = extract_sheets(payload)

    workbook = load_workbook(args.output)
    missing_in_template = [sheet for sheet in rows_by_sheet if sheet not in workbook.sheetnames]
    if missing_in_template:
        raise ValueError(f"Template is missing sheets: {missing_in_template}")

    missing_required_json = [sheet for sheet in REQUIRED_SHEETS if sheet not in rows_by_sheet]
    if missing_required_json and not args.allow_partial:
        raise ValueError(f"Report JSON is missing required sheets: {missing_required_json}")

    for sheet_name in REQUIRED_SHEETS:
        if sheet_name in workbook.sheetnames:
            workbook[sheet_name].sheet_view.showGridLines = False

    for sheet_name, rows in rows_by_sheet.items():
        write_sheet(workbook[sheet_name], rows, args.font)

    workbook.save(args.output)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
