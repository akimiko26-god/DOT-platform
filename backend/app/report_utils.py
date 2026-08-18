"""Утилиты отчётов: фильтры, подписи, экспорт XLSX."""

from __future__ import annotations

from datetime import datetime, timedelta
from io import BytesIO
from typing import Any, Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Query, Session

from app.models import Lead, LeadSource, LeadStatus

STATUS_RU = {
    LeadStatus.new: "Новая",
    LeadStatus.in_progress: "В работе",
    LeadStatus.waiting: "Ожидает ответа",
    LeadStatus.done: "Выполнена",
    LeadStatus.cancelled: "Отменена",
}

SOURCE_RU = {
    LeadSource.website: "Сайт",
    LeadSource.landing: "Лендинг",
    LeadSource.qr: "QR",
    LeadSource.form: "Форма",
    LeadSource.whatsapp: "WhatsApp",
    LeadSource.telegram: "Telegram",
    LeadSource.other: "Другое",
}


def parse_date(value: str | None, default: datetime | None = None) -> datetime | None:
    if not value:
        return default
    try:
        return datetime.strptime(value.strip()[:10], "%Y-%m-%d")
    except ValueError:
        return default


def default_date_from() -> datetime:
    return datetime.utcnow() - timedelta(days=30)


def apply_lead_filters(
    q: Query,
    *,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    status: str | None = None,
    source: str | None = None,
) -> Query:
    if date_from:
        q = q.filter(Lead.created_at >= date_from)
    if date_to:
        end = date_to.replace(hour=23, minute=59, second=59)
        q = q.filter(Lead.created_at <= end)
    if status:
        try:
            q = q.filter(Lead.status == LeadStatus(status))
        except ValueError:
            pass
    if source:
        try:
            q = q.filter(Lead.source == LeadSource(source))
        except ValueError:
            pass
    return q


def status_label(status: LeadStatus | str) -> str:
    if isinstance(status, LeadStatus):
        return STATUS_RU.get(status, status.value)
    try:
        return STATUS_RU.get(LeadStatus(status), status)
    except ValueError:
        return str(status)


def source_label(source: LeadSource | str) -> str:
    if isinstance(source, LeadSource):
        return SOURCE_RU.get(source, source.value)
    try:
        return SOURCE_RU.get(LeadSource(source), source)
    except ValueError:
        return str(source)


def fmt_dt(dt: datetime | None) -> str:
    if not dt:
        return "—"
    return dt.strftime("%d.%m.%Y %H:%M")


def lead_kpis(leads: list[Lead]) -> dict[str, Any]:
    processed = sum(
        1 for l in leads if l.status in (LeadStatus.in_progress, LeadStatus.waiting, LeadStatus.done)
    )
    done = sum(1 for l in leads if l.status == LeadStatus.done)
    cancelled = sum(1 for l in leads if l.status == LeadStatus.cancelled)
    new = sum(1 for l in leads if l.status == LeadStatus.new)
    with_comments = sum(1 for l in leads if l.comments)
    return {
        "total": len(leads),
        "new": new,
        "processed": processed,
        "done": done,
        "cancelled": cancelled,
        "in_progress": sum(1 for l in leads if l.status == LeadStatus.in_progress),
        "waiting": sum(1 for l in leads if l.status == LeadStatus.waiting),
        "with_comments": with_comments,
        "completion_rate": round(done / len(leads) * 100, 1) if leads else 0.0,
    }


def build_xlsx(
    title: str,
    headers: list[str],
    rows: Iterable[list[Any]],
    *,
    sheet_name: str = "Отчёт",
    meta_lines: list[str] | None = None,
) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2563A8")
    title_font = Font(bold=True, size=14)

    row_idx = 1
    ws.cell(row=row_idx, column=1, value=title).font = title_font
    if headers:
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=max(len(headers), 1))
    row_idx += 1

    if meta_lines:
        for line in meta_lines:
            ws.cell(row=row_idx, column=1, value=line)
            row_idx += 1
        row_idx += 1

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row_idx, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    row_idx += 1

    for data_row in rows:
        for col, val in enumerate(data_row, 1):
            cell = ws.cell(row=row_idx, column=col, value=val)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        row_idx += 1

    for col in range(1, len(headers) + 1):
        letter = get_column_letter(col)
        max_len = len(str(headers[col - 1]))
        for r in range(1, row_idx):
            val = ws.cell(row=r, column=col).value
            if val is not None:
                max_len = max(max_len, min(len(str(val)), 48))
        ws.column_dimensions[letter].width = max(10, min(max_len + 2, 42))

    ws.freeze_panes = ws.cell(row=(4 if meta_lines else 3), column=1)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
