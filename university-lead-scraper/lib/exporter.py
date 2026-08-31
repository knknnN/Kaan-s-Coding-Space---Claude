"""Exports collected contacts to a multi-sheet Excel workbook."""
from __future__ import annotations

from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from .models import Contact, ROW_HEADERS

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def _write_sheet(ws, contacts: list[Contact]):
    ws.append(ROW_HEADERS)
    for col in range(1, len(ROW_HEADERS) + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    for c in contacts:
        ws.append(c.as_row())
    for col in range(1, len(ROW_HEADERS) + 1):
        letter = get_column_letter(col)
        max_len = max(
            [len(str(ws.cell(row=1, column=col).value))]
            + [len(str(ws.cell(row=r, column=col).value or "")) for r in range(2, ws.max_row + 1)]
        )
        ws.column_dimensions[letter].width = min(max(12, max_len + 2), 50)
    ws.freeze_panes = "A2"


def export_to_excel(
    university: str,
    priority_contacts: list[Contact],
    staff_contacts: list[Contact],
    pages_visited: int,
    errors: int,
    output_path: str,
):
    wb = Workbook()

    ws_priority = wb.active
    ws_priority.title = "Priority Contacts"
    _write_sheet(ws_priority, priority_contacts)

    ws_staff = wb.create_sheet("Academic Staff")
    _write_sheet(ws_staff, staff_contacts)

    ws_summary = wb.create_sheet("Summary")
    total = len(priority_contacts) + len(staff_contacts)
    with_email = sum(1 for c in priority_contacts + staff_contacts if c.email)
    with_phone = sum(1 for c in priority_contacts + staff_contacts if c.phone)
    rows = [
        ("University", university),
        ("Scrape Date", date.today().isoformat()),
        ("Pages Visited", pages_visited),
        ("Errors", errors),
        ("Total Contacts Found", total),
        ("Priority Contacts", len(priority_contacts)),
        ("Academic Staff Contacts", len(staff_contacts)),
        ("Contacts with Email", with_email),
        ("Contacts with Phone", with_phone),
        ("Email Coverage %", round(100 * with_email / total, 1) if total else 0),
        ("Phone Coverage %", round(100 * with_phone / total, 1) if total else 0),
    ]
    ws_summary.append(["Metric", "Value"])
    for col in (1, 2):
        cell = ws_summary.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for label, value in rows:
        ws_summary.append([label, value])
    ws_summary.column_dimensions["A"].width = 28
    ws_summary.column_dimensions["B"].width = 20

    wb.save(output_path)
    return output_path
