from __future__ import annotations

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotpart.database import BoardRecord, BoardRepository

TEXT_FIELDS = (
    "category",
    "status",
    "device_name",
    "product_type",
    "product_version",
    "model_number",
    "part_number",
    "region_code",
    "imei1",
    "imei2",
    "serial_number",
    "ecid",
    "activation_state",
    "transport",
    "notes",
)
INTEGER_FIELDS = ("marketed_capacity_gb", "reported_capacity_bytes")
EXPORT_FIELDS = ("board_code", *TEXT_FIELDS[:2], *TEXT_FIELDS[2:], *INTEGER_FIELDS)


@dataclass(slots=True)
class ImportSummary:
    created: int = 0
    duplicates: int = 0
    failed: int = 0
    messages: list[str] | None = None

    def __post_init__(self) -> None:
        if self.messages is None:
            self.messages = []


def _safe_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text


def _optional_integer(value: Any, field_name: str) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} باید عدد صحیح باشد.") from exc
    if not number.is_integer():
        raise ValueError(f"{field_name} باید عدد صحیح باشد.")
    parsed = int(number)
    if parsed < 0:
        raise ValueError(f"{field_name} نمی‌تواند منفی باشد.")
    if field_name == "marketed_capacity_gb" and parsed == 0:
        return None
    return parsed


def _record_from_row(row: dict[str, Any]) -> BoardRecord:
    """Convert external fields into a new local board without importing foreign IDs."""
    values: dict[str, Any] = {}
    for name in TEXT_FIELDS:
        text_value = _safe_text(row.get(name))
        # The local SQLite schema requires notes to be non-NULL.
        # Missing or blank file cells should therefore become an empty string.
        values[name] = "" if name == "notes" and text_value is None else text_value
    for name in INTEGER_FIELDS:
        values[name] = _optional_integer(row.get(name), name)

    if not values.get("status"):
        values["status"] = "icloud_locked"
    if not values.get("category"):
        values["category"] = "iphone_logic_board"
    return BoardRecord(**values)


def _records_to_rows(records: Iterable[BoardRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in records:
        row: dict[str, Any] = {"board_code": record.code or ""}
        for name in (*TEXT_FIELDS, *INTEGER_FIELDS):
            value = getattr(record, name)
            row[name] = "" if value is None else value
        rows.append(row)
    return rows


def export_csv(records: Iterable[BoardRecord], output_path: str | Path) -> int:
    """Export board records as UTF-8 with BOM; IMEI and serial remain text."""
    rows = _records_to_rows(records)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def export_xlsx(records: Iterable[BoardRecord], output_path: str | Path) -> int:
    """Export board records to an Excel workbook with identifiers stored as text."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    rows = _records_to_rows(records)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Boards"
    sheet.append(list(EXPORT_FIELDS))
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(fill_type="solid", fgColor="243B5A")
    for row in rows:
        sheet.append([row.get(name, "") for name in EXPORT_FIELDS])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    text_columns = {name for name in TEXT_FIELDS}
    for column_index, name in enumerate(EXPORT_FIELDS, start=1):
        letter = get_column_letter(column_index)
        sheet.column_dimensions[letter].width = min(
            32,
            max(14, len(name) + 2),
        )
        if name in text_columns:
            for row_index in range(2, sheet.max_row + 1):
                sheet.cell(row=row_index, column=column_index).number_format = "@"

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return len(rows)


def _import_rows(
    rows: Iterable[dict[str, Any]],
    repository: BoardRepository,
) -> ImportSummary:
    summary = ImportSummary()
    for row_number, row in enumerate(rows, start=2):
        if not any(value not in (None, "") for value in row.values()):
            continue
        try:
            record = _record_from_row(row)
            duplicate = repository.find_duplicate_by_identifiers(
                imei1=record.imei1,
                imei2=record.imei2,
                serial_number=record.serial_number,
                ecid=record.ecid,
            )
            if duplicate is not None:
                summary.duplicates += 1
                summary.messages.append(
                    f"سطر {row_number}: شناسه با رکورد {duplicate.code} تکراری است."
                )
                continue
            repository.create(record)
            summary.created += 1
        except Exception as exc:  # noqa: BLE001 - record row errors and continue import
            summary.failed += 1
            if len(summary.messages) < 100:
                summary.messages.append(
                    f"سطر {row_number}: {type(exc).__name__}: {exc}"
                )
    return summary


def _validate_headers(headers: list[str]) -> None:
    known = set(EXPORT_FIELDS)
    if not set(headers).intersection(known - {"board_code"}):
        raise ValueError(
            "ستون‌های فایل با الگوی Dotpart Label Studio سازگار نیستند. "
            "از فایل نمونه صادرشده توسط برنامه استفاده کنید."
        )


def import_csv(input_path: str | Path, repository: BoardRepository) -> ImportSummary:
    path = Path(input_path)
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = [str(name).strip() for name in (reader.fieldnames or [])]
        _validate_headers(headers)
        rows = (
            {str(key).strip(): value for key, value in row.items() if key is not None}
            for row in reader
        )
        return _import_rows(rows, repository)


def import_xlsx(input_path: str | Path, repository: BoardRepository) -> ImportSummary:
    from openpyxl import load_workbook

    path = Path(input_path)
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook["Boards"] if "Boards" in workbook.sheetnames else workbook.active
        iterator = sheet.iter_rows(values_only=True)
        try:
            header_row = next(iterator)
        except StopIteration as exc:
            raise ValueError("فایل Excel خالی است.") from exc
        headers = [str(value).strip() if value is not None else "" for value in header_row]
        _validate_headers(headers)

        def rows() -> Iterable[dict[str, Any]]:
            for values in iterator:
                yield {
                    headers[index]: value
                    for index, value in enumerate(values)
                    if index < len(headers) and headers[index]
                }

        return _import_rows(rows(), repository)
    finally:
        workbook.close()
