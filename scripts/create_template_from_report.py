#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
from copy import copy
from pathlib import Path
from typing import Any

try:
    from openpyxl import load_workbook
    from openpyxl.cell.cell import MergedCell
    from openpyxl.styles import Alignment
except ImportError as exc:
    raise SystemExit("缺少 openpyxl。请先安装 requirements.txt，或使用桌面 Agent 内置 Python 运行时。") from exc


TITLE_BY_SHEET = {
    "总结": "{{销售顾问}}-{{客户称呼}}-{{手机尾号}}-{{车型}} 用户洞察报告——一句话看点",
    "客户基础画像": "{{销售顾问}}-{{客户称呼}}-{{手机尾号}}-{{车型}} 用户洞察报告——客户基础画像",
    "核心购车需求": "核心购车需求（洞察为什么买）",
    "购车决策路径": "购车决策路径（看车—体验—算价—比较—离店）",
    "客户深层价值洞察": "客户深层价值洞察（表层诉求背后的真实心理）",
    "展厅体验评分表": "{{销售顾问}} 展厅体验评分表（客户：{{客户称呼}} / 车型：{{车型}}）",
    "议价过程全链路分析": "议价过程全链路分析",
    "跟进策略及评级": "跟进策略及评级",
    "销售顾问动作缺失项": "销售顾问动作缺失项",
}

STALE_PATTERN = re.compile(
    r"("
    r"\d{4}/\d{2}/\d{2}"
    r"|\d{3,4}"
    r"|[\u4e00-\u9fa5]{1,4}(先生|女士|小姐|总)"
    r"|客户[:：]?\s*[\u4e00-\u9fa5]{1,6}"
    r")"
)


def set_font_name(cell: Any, font_name: str) -> None:
    if isinstance(cell, MergedCell):
        return
    font = copy(cell.font)
    font.name = font_name
    cell.font = font
    cell.alignment = Alignment(wrap_text=True, vertical=cell.alignment.vertical or "top", horizontal=cell.alignment.horizontal)


def row_values(ws: Any, row_idx: int) -> list[Any]:
    return [ws.cell(row_idx, col).value for col in range(1, ws.max_column + 1)]


def is_blank(value: Any) -> bool:
    return value in (None, "")


def is_section_row(values: list[Any]) -> bool:
    first = "" if not values or values[0] is None else str(values[0]).strip()
    return bool(first) and all(is_blank(value) for value in values[1:]) and (first.startswith("（") or len(first) <= 18)


def is_header_row(row_idx: int, values: list[Any], previous_was_section: bool) -> bool:
    if row_idx == 2:
        return True
    return previous_was_section and any(not is_blank(value) for value in values)


def clean_label(value: Any) -> Any:
    if isinstance(value, str):
        return STALE_PATTERN.sub("{{示例值}}", value)
    return value


def placeholder(sheet_name: str, row_idx: int, col_idx: int, header: Any) -> str:
    header_text = str(header).strip() if header not in (None, "") else f"列{col_idx}"
    header_text = re.sub(r"[\s/]+", "", header_text)
    return f"{{{{{sheet_name}_{row_idx}_{header_text}}}}}"


def nearest_header(headers_by_col: dict[int, Any], col_idx: int) -> Any:
    return headers_by_col.get(col_idx) or f"列{col_idx}"


def convert_workbook(source: Path, output: Path, font_name: str) -> None:
    workbook = load_workbook(source)
    for worksheet in workbook.worksheets:
        previous_was_section = False
        headers_by_col: dict[int, Any] = {}
        for row_idx in range(1, worksheet.max_row + 1):
            values = row_values(worksheet, row_idx)
            section = is_section_row(values)
            header = is_header_row(row_idx, values, previous_was_section)

            for col_idx in range(1, worksheet.max_column + 1):
                cell = worksheet.cell(row_idx, col_idx)
                if isinstance(cell, MergedCell):
                    continue
                set_font_name(cell, font_name)

                if row_idx == 1 and col_idx == 1:
                    cell.value = TITLE_BY_SHEET.get(worksheet.title, "{{报告标题}}")
                    continue
                if row_idx == 1:
                    cell.value = None
                    continue

                if section or header:
                    cell.value = clean_label(cell.value)
                    if header and not is_blank(cell.value):
                        headers_by_col[col_idx] = cell.value
                    continue

                if worksheet.title == "总结":
                    if col_idx == 1:
                        cell.value = clean_label(cell.value)
                    else:
                        cell.value = placeholder(worksheet.title, row_idx, col_idx, nearest_header(headers_by_col, col_idx))
                    continue

                if worksheet.title == "展厅体验评分表" and row_idx >= 3:
                    if col_idx <= 7:
                        cell.value = clean_label(cell.value)
                    else:
                        cell.value = placeholder(worksheet.title, row_idx, col_idx, nearest_header(headers_by_col, col_idx))
                    continue

                if col_idx == 1 and isinstance(cell.value, str) and len(cell.value) <= 24:
                    cell.value = clean_label(cell.value)
                else:
                    cell.value = placeholder(worksheet.title, row_idx, col_idx, nearest_header(headers_by_col, col_idx))

            previous_was_section = section

    output.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output)


def main() -> int:
    parser = argparse.ArgumentParser(description="Turn one finished insight report into a reusable placeholder template.")
    parser.add_argument("source_report", type=Path)
    parser.add_argument("output_template", type=Path)
    parser.add_argument("--font", default="微软雅黑")
    args = parser.parse_args()

    if not args.source_report.exists():
        raise FileNotFoundError(args.source_report)
    convert_workbook(args.source_report, args.output_template, args.font)
    print(args.output_template)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
