"""Write the take-off to an Excel workbook with live formulas."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .core import Result
from .mapping import Mapping

BOLD = Font(bold=True)
HEAD_FILL = PatternFill("solid", fgColor="DDEBF7")

SUMMARY_HEAD = ["Item", "Measure", "Unit", "Net qty", "Waste", "Gross qty", "Rate", "Amount", "Net qty (tool check)"]
DETAIL_HEAD = ["Item", "Handle", "Layer", "Type", "Quantity", "Unit", "X (m)", "Y (m)"]


def _header(ws, cols):
    ws.append(cols)
    for c in ws[1]:
        c.font = BOLD
        c.fill = HEAD_FILL
    ws.freeze_panes = "A2"


def write_workbook(result: Result, mapping: Mapping, path: str | Path, drawing: str = "") -> Path:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    detail = wb.create_sheet("Detail")
    unmapped = wb.create_sheet("Unmapped")
    info = wb.create_sheet("Info")

    _header(detail, DETAIL_HEAD)
    for r in result.rows:
        detail.append([r.item, r.handle, r.layer, r.dxftype, round(r.quantity, 6), r.unit, round(r.x, 4), round(r.y, 4)])
    last = detail.max_row

    head = list(SUMMARY_HEAD)
    if mapping.rate_note:
        head[6] = f"Rate ({mapping.rate_note})"
    _header(summary, head)
    totals = result.totals()
    for n, item in enumerate(mapping.items, start=2):
        summary.append([
            item.name, item.measure, item.unit,
            f"=SUMIF(Detail!$A$2:$A${last},A{n},Detail!$E$2:$E${last})",
            item.waste,
            f"=D{n}*(1+E{n})",
            item.rate,
            f'=IF(G{n}="","",F{n}*G{n})',
            round(totals.get(item.name, 0.0), 6),  # plain value written by the tool, for checking
        ])
        summary[f"E{n}"].number_format = "0%"
        for col in "DFI":
            summary[f"{col}{n}"].number_format = "#,##0.000"
        summary[f"H{n}"].number_format = "#,##0.00"
    end = summary.max_row
    summary.append([])
    summary.append(["Total amount", None, None, None, None, None, None, f"=SUM(H2:H{end})"])
    summary[f"A{end + 2}"].font = BOLD
    summary[f"H{end + 2}"].number_format = "#,##0.00"
    if mapping.rate_note:
        summary.append([f"Rates: {mapping.rate_note}"])

    _header(unmapped, ["Layer", "Type", "Entities", "Reason"])
    for (layer, t), n in sorted(result.unmapped.items()):
        unmapped.append([layer, t, n, "layer/block not in mapping, or wrong entity type"])
    for layer, n in sorted(result.skipped.items()):
        unmapped.append([layer, "(any)", n, "layer frozen or off: skipped"])

    info.append(["Drawing", drawing])
    info.append(["Drawing units", result.unit_name])
    info.append(["Metres per drawing unit", result.scale])
    for w in result.warnings:
        info.append(["Warning", w])
    for c in info["A"]:
        c.font = BOLD

    for ws in (summary, detail, unmapped, info):
        for i, col in enumerate(ws.iter_cols(max_row=min(ws.max_row, 200)), start=1):
            width = max((12 if str(c.value).startswith("=") else len(str(c.value)) for c in col if c.value is not None), default=8)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width + 2), 60)
        ws.page_setup.orientation = "landscape"  # print one page wide
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    wb.save(path)
    return Path(path)
