from __future__ import annotations

from pathlib import Path
from typing import Any

from dotpart.printing.profiles import PrinterCalibration
from dotpart.printing.renderer import LabelRenderer
from dotpart.printing.sheet import SheetLayout
from dotpart.templates.models import LabelTemplate


def _records_per_page(template: LabelTemplate, layout: SheetLayout) -> int:
    columns, rows = layout.fit_grid(template.width_mm, template.height_mm)
    return columns * rows


def _page_size(layout: SheetLayout) -> Any:
    from PySide6.QtCore import QSizeF
    from PySide6.QtGui import QPageSize

    return QPageSize(
        QSizeF(layout.page_width_mm, layout.page_height_mm),
        QPageSize.Unit.Millimeter,
        "Dotpart custom sheet",
    )


def configure_printer(printer: Any, layout: SheetLayout) -> None:
    """Configure full-page physical coordinates before opening the print dialog."""
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QPageLayout

    layout.validate()
    # Full-page mode places painter origin at the paper's top-left. Non-printable
    # hardware margins are clipped by the printer, never compensated by scaling.
    printer.setFullPage(True)
    printer.setPageSize(_page_size(layout))
    printer.setPageMargins(
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )


def export_sheet_pdf(
    output_path: str | Path,
    template: LabelTemplate,
    records: list[dict[str, Any]],
    layout: SheetLayout,
    *,
    resolution_dpi: int = 300,
) -> int:
    """Create a multi-page PDF using the same physical renderer as printer output."""
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QPageLayout, QPainter, QPdfWriter

    template.validate()
    layout.validate()
    writer = QPdfWriter(str(output_path))
    writer.setResolution(resolution_dpi)
    writer.setPageSize(_page_size(layout))
    writer.setPageMargins(
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )

    painter = QPainter()
    if not painter.begin(writer):
        raise RuntimeError("Could not start the PDF painter.")
    try:
        page_rect = painter.viewport()
        if calibration is not None:
            calibration.validate()
            if calibration.printer_name != printer.printerName().strip():
                raise ValueError("Calibration profile belongs to a different printer.")
            pixels_per_mm = printer.resolution() / 25.4
            painter.translate(
                calibration.offset_x_mm * pixels_per_mm,
                calibration.offset_y_mm * pixels_per_mm,
            )
            painter.scale(calibration.scale_x, calibration.scale_y)
        renderer = LabelRenderer()
        capacity = _records_per_page(template, layout)
        total = 0
        for start in range(0, len(records), capacity):
            if start and not writer.newPage():
                raise RuntimeError("Could not create the next PDF page.")
            batch = records[start : start + capacity]
            total += renderer.render_sheet(painter, template, batch, layout, page_rect)
        return total
    finally:
        painter.end()


def print_sheet(
    printer: Any,
    template: LabelTemplate,
    records: list[dict[str, Any]],
    layout: SheetLayout,
    calibration: PrinterCalibration | None = None,
) -> int:
    """Render all records to a full-page QPrinter, spanning as many pages as needed."""
    from PySide6.QtGui import QPainter

    template.validate()
    configure_printer(printer, layout)

    painter = QPainter()
    if not painter.begin(printer):
        raise RuntimeError("Could not start the printer painter.")
    try:
        page_rect = painter.viewport()
        renderer = LabelRenderer()
        capacity = _records_per_page(template, layout)
        total = 0
        for start in range(0, len(records), capacity):
            if start and not printer.newPage():
                raise RuntimeError("Could not advance the printer to the next page.")
            batch = records[start : start + capacity]
            total += renderer.render_sheet(painter, template, batch, layout, page_rect)
        return total
    finally:
        painter.end()
