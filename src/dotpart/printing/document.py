from __future__ import annotations

from pathlib import Path
from typing import Any

from dotpart.printing.renderer import LabelRenderer
from dotpart.printing.sheet import SheetLayout
from dotpart.templates.models import LabelTemplate


def export_sheet_pdf(
    output_path: str | Path,
    template: LabelTemplate,
    records: list[dict[str, Any]],
    layout: SheetLayout,
    *,
    resolution_dpi: int = 300,
) -> int:
    """Create one-page PDF using the same renderer as direct printer output."""
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter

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
        return LabelRenderer().render_sheet(
            painter, template, records, layout, page_rect
        )
    finally:
        painter.end()


def print_sheet(
    printer: Any,
    template: LabelTemplate,
    records: list[dict[str, Any]],
    layout: SheetLayout,
) -> int:
    """Render a sheet to an already-configured QPrinter (driver selected by caller)."""
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter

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
        return LabelRenderer().render_sheet(
            painter, template, records, layout, page_rect
        )
    finally:
        painter.end()
