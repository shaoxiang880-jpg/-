#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


TEXT_EXTENSIONS = {".txt", ".md"}
DOCX_EXTENSIONS = {".docx"}
XLSX_EXTENSIONS = {".xlsx", ".xlsm"}


def read_text_file(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(errors="replace")


def docx_with_python_docx(path: Path) -> str:
    from docx import Document  # type: ignore

    document = Document(path)
    lines = [f"# {path.name}"]
    for paragraph in document.paragraphs:
        text = " ".join(paragraph.text.split())
        if text:
            lines.append(text)
    for table_index, table in enumerate(document.tables, start=1):
        lines.append(f"\n[Table {table_index}]")
        for row in table.rows:
            cells = [" ".join(cell.text.split()) for cell in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def docx_with_stdlib(path: Path) -> str:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    lines = [f"# {path.name}"]
    for paragraph in root.findall(".//w:p", ns):
        texts = [node.text for node in paragraph.findall(".//w:t", ns) if node.text]
        text = " ".join("".join(texts).split())
        if text:
            lines.append(text)
    return "\n".join(lines)


def read_docx(path: Path) -> str:
    try:
        return docx_with_python_docx(path)
    except ImportError:
        return docx_with_stdlib(path)


def workbook_summary(path: Path) -> dict:
    try:
        from openpyxl import load_workbook  # type: ignore
        from openpyxl.utils import get_column_letter  # type: ignore
    except ImportError as exc:
        raise SystemExit("缺少 openpyxl。请先安装 requirements.txt，或使用桌面 Agent 内置 Python 运行时。") from exc

    workbook = load_workbook(path, data_only=False)
    result = {"path": str(path), "sheets": []}
    for worksheet in workbook.worksheets:
        non_empty_rows = []
        for row in worksheet.iter_rows(
            min_row=1,
            max_row=worksheet.max_row,
            min_col=1,
            max_col=worksheet.max_column,
        ):
            values = [cell.value for cell in row]
            if any(value not in (None, "") for value in values):
                non_empty_rows.append(values)
        result["sheets"].append(
            {
                "title": worksheet.title,
                "max_row": worksheet.max_row,
                "max_column": worksheet.max_column,
                "merged_ranges": [str(rng) for rng in worksheet.merged_cells.ranges],
                "column_widths": {
                    get_column_letter(index): worksheet.column_dimensions[get_column_letter(index)].width
                    for index in range(1, worksheet.max_column + 1)
                    if worksheet.column_dimensions[get_column_letter(index)].width
                },
                "non_empty_rows": non_empty_rows,
            }
        )
    return result


def extract_one(path: Path, mode: str | None) -> str:
    suffix = path.suffix.lower()
    selected = mode or {
        **{ext: "text" for ext in TEXT_EXTENSIONS},
        **{ext: "docx" for ext in DOCX_EXTENSIONS},
        **{ext: "xlsx" for ext in XLSX_EXTENSIONS},
    }.get(suffix)

    if selected == "text":
        return read_text_file(path)
    if selected == "docx":
        return read_docx(path)
    if selected == "xlsx":
        return json.dumps(workbook_summary(path), ensure_ascii=False, indent=2)
    raise ValueError(f"Unsupported file type: {path}")


def extract_folder(path: Path) -> str:
    parts: list[str] = []
    candidates = [
        file
        for file in sorted(path.rglob("*"))
        if file.is_file()
        and not file.name.startswith("~$")
        and file.suffix.lower() in (TEXT_EXTENSIONS | DOCX_EXTENSIONS)
    ]
    for file in candidates:
        parts.append(f"\n\n===== {file.relative_to(path)} =====\n")
        parts.append(extract_one(file, None))
    return "\n".join(parts).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract transcript text or workbook structure.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--mode", choices=["text", "docx", "xlsx"], help="Force extraction mode.")
    args = parser.parse_args()

    if not args.input.exists():
        raise FileNotFoundError(args.input)

    content = extract_folder(args.input) if args.input.is_dir() else extract_one(args.input, args.mode)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="utf-8")
    else:
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
