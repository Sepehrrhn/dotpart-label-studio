from __future__ import annotations

from pathlib import Path
from typing import Any

from dotpart.printing.renderer import LabelRenderer
from dotpart.printing.sheet import SheetLayout
from dotpart.templates.models import LabelTemplate


def _records_per_page(template: LabelTemplate, layout: SheetLayout) -> int:
    columns, rows = layout.fit_grid(template.width_mm, template.height_mm)
    return columns * rows


def export_sheet_pdf(
    output_path: str | Path,
    template: LabelTemplate,
    records: list[dict[str, Any]],
    layout: SheetLayout,
    *,
    resolution_dpi: int = 300,
) -> int:
    """Create a multi-page PDF using the same physical renderer as printer output."""
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter

    template.validate()
    layout.validate()
    writer = QPdfWriter(str(output_path))
    writer.setResolution(resolution_dpi)
    page_size = QPageSize(
        QSizeF(layout.page_width_mm, layout.page_height_mm),
        QPageSize.Unit.Millimeter,
        "Dotpart custom sheet",
    )
    writer.setPageSize(page_size)
    writer.setPageMargins(
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )

    painter = QPainter()
    if not painter.begin(writer):
        raise RuntimeError("Could not start the PDF painter.")
    try:
        page_rect = painter.viewport()
        renderer = LabelRenderer()
        capacity = _records_per_page(template, layout)
        total = 0
        for start in range(0, len(records), capacity):
            if start:
                if not writer.newPage():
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
) -> int:
    """Render all records to an already-configured QPrinter, spanning as many pages as needed."""
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter

    template.validate()
    layout.validate()
    printer.setPageSize(
        QPageSize(
            QSizeF(layout.page_width_mm, layout.page_height_mm),
            QPageSize.Unit.Millimeter,
            "Dotpart custom sheet",
        )
    )
    printer.setPageMargins(
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )
    painter = QPainter()
    if not painter.begin(printer):
        raise RuntimeError("Could not start the printer painter.")
    try:
        page_rect = painter.viewport()
        renderer = LabelRenderer()
        capacity = _records_per_page(template, layout)
        total = 0
        for start in range(0, len(records), capacity):
            if start:
                if not printer.newPage():
                    raise RuntimeError("Could not advance the printer to the next page.")
            batch = records[start : start + capacity]
            total += renderer.render_sheet(painter, template, batch, layout, page_rect)
        return total
    finally:
        painter.end()
