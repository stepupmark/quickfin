"""PDF and Excel rendering, behind one seam.

No view imports a PDF or spreadsheet library directly; they call :func:`render_pdf` and
:func:`render_xlsx` here. That keeps the library choice swappable and, more importantly,
keeps the *only* two dependencies Phase 2 adds (``openpyxl`` and ``reportlab``) in one
module. Both are pure Python, so they work on Windows without native libraries - which is
why ``WeasyPrint`` is deliberately not used.
"""

from __future__ import annotations

import decimal
from io import BytesIO
from typing import Any, Iterable, Sequence
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_HEADING_BG = colors.HexColor("#1f3b57")
_HEADING_FG = colors.white
_GRID = colors.HexColor("#c9d3dd")
_STRIPE = colors.HexColor("#f2f5f8")

_XLSX_HEADER_FILL = PatternFill("solid", fgColor="1F3B57")
_XLSX_HEADER_FONT = Font(bold=True, color="FFFFFF")

#: A PDF section is one of these. ``("table", (headers, rows))`` is the workhorse.
Section = tuple[str, Any]


class Raw:
    """Marks a string as trusted reportlab markup.

    Every other value is XML-escaped before it reaches reportlab, so a customer whose
    name contains ``&`` cannot break - or inject into - a rendered PDF.
    """

    __slots__ = ("value",)

    def __init__(self, value: Any):
        self.value = str(value)

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.value


def _pdf_value(value: Any) -> str:
    """Render any cell value as the string a PDF table cell shows."""
    if value is None:
        return ""
    if isinstance(value, decimal.Decimal):
        return format(value, "f")
    return str(value)


def _markup(value: Any) -> str:
    """Escaped reportlab markup for ``value`` (unless it is already :class:`Raw`)."""
    if isinstance(value, Raw):
        return value.value
    return escape(_pdf_value(value))


def _pdf_cell(value: Any) -> Any:
    """Wrap strings in ``Paragraph`` so long text wraps instead of overflowing."""
    if isinstance(value, Paragraph):
        return value
    return Paragraph(_markup(value) or "&nbsp;", _cell_style())


def _cell_style() -> ParagraphStyle:
    return ParagraphStyle(
        "cell", fontName="Helvetica", fontSize=8, leading=10, spaceAfter=0
    )


def build_pdf(*, title: str, sections: Iterable[Section]) -> bytes:
    """Render a titled document made of text, table and spacer sections."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=title,
    )

    styles = getSampleStyleSheet()
    heading = ParagraphStyle(
        "heading", parent=styles["Title"], fontSize=16, spaceAfter=6, textColor=_HEADING_BG
    )
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=12)

    flowables: list[Any] = [Paragraph(_markup(title), heading)]
    for kind, payload in sections:
        if kind == "text":
            flowables.append(Paragraph(_markup(payload) or "&nbsp;", body))
            flowables.append(Spacer(1, 3 * mm))
        elif kind == "spacer":
            flowables.append(Spacer(1, float(payload) * mm))
        elif kind == "table":
            headers, rows = payload
            flowables.append(_pdf_table(headers, rows))
            flowables.append(Spacer(1, 4 * mm))

    document.build(flowables)
    return buffer.getvalue()


def _pdf_table(headers: Sequence[Any], rows: Iterable[Sequence[Any]]) -> Table:
    data = [[_pdf_cell(cell) for cell in headers]]
    data.extend([_pdf_cell(cell) for cell in row] for row in rows)

    table = Table(data, repeatRows=1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), _HEADING_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), _HEADING_FG),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, _GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for index in range(2, len(data), 2):
        style.append(("BACKGROUND", (0, index), (-1, index), _STRIPE))
    table.setStyle(TableStyle(style))
    return table


def render_pdf(*, title: str, sections: Iterable[Section]) -> bytes:
    """Public entry point: a titled PDF built from :func:`build_pdf` sections."""
    return build_pdf(title=title, sections=sections)


def _xlsx_cell(value: Any) -> Any:
    """Excel cannot store a ``Decimal`` directly, so money becomes a float here.

    This is the one place a money value becomes a binary float, and it happens after
    the value has already been fixed to four decimal places - so the exported figure is
    exact for all realistic amounts. The API and PDF paths keep the string form.
    """
    if value is None:
        return ""
    if isinstance(value, decimal.Decimal):
        return float(value)
    return value


def build_workbook(sheets: Iterable[dict]) -> bytes:
    """Render one or more worksheets.

    Each sheet is ``{"name": str, "title": str, "headers": [...], "rows": [[...]]}``.
    """
    workbook = Workbook()
    workbook.remove(workbook.active)

    for sheet in sheets:
        worksheet = workbook.create_sheet(title=(sheet.get("name") or "Report")[:31])
        headers = list(sheet.get("headers") or [])
        rows = list(sheet.get("rows") or [])

        if sheet.get("title"):
            worksheet.append([sheet["title"]])
            worksheet.cell(row=1, column=1).font = Font(bold=True, size=12)

        worksheet.append(headers)
        header_row = worksheet.max_row
        for column in range(1, len(headers) + 1):
            cell = worksheet.cell(row=header_row, column=column)
            cell.fill = _XLSX_HEADER_FILL
            cell.font = _XLSX_HEADER_FONT
            cell.alignment = Alignment(horizontal="left")

        for row in rows:
            worksheet.append([_xlsx_cell(cell) for cell in row])

        for index, header in enumerate(headers, start=1):
            worksheet.column_dimensions[get_column_letter(index)].width = max(
                12, min(40, len(str(header)) + 6)
            )

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def render_xlsx(*, title: str, headers: Sequence[Any], rows: Iterable[Sequence[Any]], sheet_name: str = "Report") -> bytes:
    """Single-sheet convenience wrapper over :func:`build_workbook`."""
    return build_workbook(
        [{"name": sheet_name, "title": title, "headers": headers, "rows": rows}]
    )


__all__ = ["Raw", "build_pdf", "build_workbook", "render_pdf", "render_xlsx"]
