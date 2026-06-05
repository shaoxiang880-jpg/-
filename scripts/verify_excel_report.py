#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

try:
    from openpyxl import load_workbook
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

ERROR_PATTERN = re.compile(r"#REF!|#DIV/0!|#VALUE!|#NAME\?|#N/A", re.IGNORECASE)


def zip_ok(path: Path) -> tuple[bool, str | None]:
    try:
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
        return bad is None, bad
    except zipfile.BadZipFile:
        return False, "BadZipFile"


def cell_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def scan_workbook(path: Path, stale: str | None) -> dict[str, Any]:
    ok, bad_member = zip_ok(path)
    result: dict[str, Any] = {
        "path": str(path),
        "zip_ok": ok,
        "bad_zip_member": bad_member,
        "required_sheets": REQUIRED_SHEETS,
        "missing_sheets": [],
        "sheet_dimensions": {},
        "formula_error_hits": [],
        "stale_hits": [],
    }
    if not ok:
        return result

    workbook = load_workbook(path, data_only=False)
    result["sheetnames"] = workbook.sheetnames
    result["missing_sheets"] = [sheet for sheet in REQUIRED_SHEETS if sheet not in workbook.sheetnames]
    stale_pattern = re.compile(stale) if stale else None

    for worksheet in workbook.worksheets:
        non_empty = 0
        result["sheet_dimensions"][worksheet.title] = {
            "max_row": worksheet.max_row,
            "max_column": worksheet.max_column,
        }
        for row in worksheet.iter_rows():
            for cell in row:
                text = cell_text(cell.value)
                if text:
                    non_empty += 1
                if text and ERROR_PATTERN.search(text):
                    result["formula_error_hits"].append({"sheet": worksheet.title, "cell": cell.coordinate, "value": text[:200]})
                if stale_pattern and text and stale_pattern.search(text):
                    result["stale_hits"].append({"sheet": worksheet.title, "cell": cell.coordinate, "value": text[:200]})
        result["sheet_dimensions"][worksheet.title]["non_empty_cells"] = non_empty

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a generated insight Excel workbook.")
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--stale", help="Regex for stale template names or forbidden sample values.")
    parser.add_argument("--json", action="store_true", help="Print JSON only.")
    args = parser.parse_args()

    if not args.workbook.exists():
        raise FileNotFoundError(args.workbook)

    result = scan_workbook(args.workbook, args.stale)
    failed = bool(
        not result["zip_ok"]
        or result["missing_sheets"]
        or result["formula_error_hits"]
        or result["stale_hits"]
    )
    result["status"] = "fail" if failed else "pass"

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"文件: {result['path']}")
        print(f"zip检查: {'通过' if result['zip_ok'] else '失败'}")
        print(f"缺失sheet: {len(result['missing_sheets'])}")
        print(f"公式错误: {len(result['formula_error_hits'])}")
        print(f"模板残留: {len(result['stale_hits'])}")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
