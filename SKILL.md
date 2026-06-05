---
name: user-insight-analysis-report
description: Generate end-to-end automotive showroom customer insight reports for desktop AI agents from sales recording transcripts, Word/TXT/DOCX files, Excel templates, scoring standards, and existing sample reports. Use when the user asks for 用户洞察报告, 单客户洞察Excel, 批量录音报告, 录音原文分析, 展厅体验评分, 购车需求/决策/议价洞察, 销售动作缺失分析, or wants to reuse a company Excel template to produce a validated .xlsx deliverable.
---

# User Insight Analysis Report

This skill turns automotive showroom recordings into a business-ready Excel 用户洞察报告. The agent reads the recording evidence, drafts structured report rows, fills the company Excel template, and verifies the workbook before delivery.

## Core Workflow

### Stable One-Command Mode

For desktop agents that may interrupt long multi-step jobs, use the stable runner first. It extracts the transcript, drafts a complete 9-sheet JSON payload, fills the Excel template, and verifies the workbook in one command:

```bash
python scripts/run_user_insight_report.py \
  --input "/path/to/recording.docx" \
  --output "/path/to/output/客户-用户洞察报告.xlsx"
```

Use optional flags when the filename does not contain clear metadata:

```bash
python scripts/run_user_insight_report.py \
  --input "/path/to/recording.docx" \
  --output "/path/to/output/report.xlsx" \
  --salesperson "销售顾问" \
  --customer "客户先生" \
  --phone-tail "0000" \
  --model "车型"
```

The runner writes intermediate files to `work/transcript.txt` and `work/report_rows.json`. Use this mode when the user wants a stable finished Excel more than a highly customized narrative.

1. Clarify the task target, input files, output format, and acceptance standard. If the user only says "做用户洞察报告", assume the default output is one Excel workbook per customer.
2. Read `references/ai_employee_manual.md` for operating instructions and `references/task_standard.md` for evidence, writing, scoring, and validation rules.
3. Extract transcript text with `scripts/extract_sources.py`. Read both paragraphs and tables for `.docx`; do not rely on filenames alone for customer facts.
4. Read `references/report_schema.md` before drafting. The standard deliverable is a 9-sheet workbook.
5. Create a JSON payload that follows `references/json_contract.md`. Each sheet is an array of rows, and each row is an array of cell values.
6. Fill the workbook with `scripts/build_report_from_json.py`, using `assets/templates/用户洞察报告模板.xlsx` or a user-supplied company template.
7. Verify with `scripts/verify_excel_report.py`. Fix formula errors, missing sheets, stale template names, or content without recording evidence.
8. Deliver only the final workbook path, key changes, and verification result unless the user asks for intermediate files.

## Standard Commands

Extract a recording:

```bash
python scripts/extract_sources.py "/path/to/recording.docx" "/path/to/work/recording.txt"
```

Inspect a template:

```bash
python scripts/extract_sources.py "/path/to/template.xlsx" "/path/to/work/template_structure.json" --mode xlsx
```

Fill a report:

```bash
python scripts/build_report_from_json.py \
  assets/templates/用户洞察报告模板.xlsx \
  work/report_rows.json \
  output/0605-销售顾问-客户先生-0000-车型-用户洞察报告.xlsx
```

Verify a report:

```bash
python scripts/verify_excel_report.py \
  output/0605-销售顾问-客户先生-0000-车型-用户洞察报告.xlsx \
  --stale "模板客户|示例客户|张三"
```

Create a reusable template from an existing finished report:

```bash
python scripts/create_template_from_report.py \
  "/path/to/finished-report.xlsx" \
  assets/templates/用户洞察报告模板.xlsx
```

## Resources

- `references/ai_employee_manual.md`: when to use this skill, required inputs, default assumptions, and AI employee operating rules.
- `references/task_standard.md`: evidence standard, field extraction checklist, scoring logic, writing style, and delivery acceptance.
- `references/report_schema.md`: the required 9-sheet workbook schema.
- `references/json_contract.md`: the exact JSON format consumed by the Excel builder.
- `assets/templates/用户洞察报告模板.xlsx`: reusable Excel template derived from a finished report and cleaned into placeholders.
- `assets/examples/report_rows_example.json`: runnable example payload for testing the template and builder.
- `scripts/run_user_insight_report.py`: one-command stable pipeline for desktop agents.
- `scripts/`: deterministic helpers for extraction, template generation, Excel building, and validation.

## Quality Bar

Do not deliver a workbook until:

- all 9 required sheets exist in the expected order;
- workbook opens through Python without zip or XML errors;
- formula-error markers scan as zero;
- stale template names scan as zero;
- long text cells wrap and row heights are readable;
- every non-obvious judgment has transcript evidence or is explicitly marked `录音未明确`, `客户未提及`, or `需销售补问`.
