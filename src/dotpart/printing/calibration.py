from __future__ import annotations

from pathlib import Path


def calibration_ticks(length_mm: int = 100) -> list[tuple[int, int]]:
    """Return tick positions in mm and their height in mm."""
    if length_mm < 10 or length_mm > 500:
        raise ValueError("Calibration ruler length must be between 10 and 500 mm.")
    result: list[tuple[int, int]] = []
    for position in range(length_mm + 1):
        if position % 10 == 0:
            height = 5
        elif position % 5 == 0:
            height = 3.5
        else:
            height = 2
        result.append((position, height))
    return result


def export_calibration_pdf(output_path: str | Path, *, length_mm: int = 100) -> None:
    """Create an A4 calibration page with horizontal/vertical 100 mm rulers and a square."""
    from PySide6.QtCore import QMarginsF, QRectF, Qt
    from PySide6.QtGui import (
        QColor,
        QFont,
        QPageLayout,
        QPageSize,
        QPainter,
        QPdfWriter,
        QPen,
    )

    ticks = calibration_ticks(length_mm)
    writer = QPdfWriter(str(output_path))
    writer.setResolution(300)
    writer.setPageSize(
        QPageSize(
            QPageSize.PageSizeId.A4,
            QPageSize.Orientation.Portrait,
        )
    )
    writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)

    painter = QPainter()
    if not painter.begin(writer):
        raise RuntimeError("Could not start calibration PDF.")

    try:
        # QPdfWriter at 300 DPI gives a predictable viewport. Convert it to mm.
        page_width_mm = 210.0
        page_height_mm = 297.0
        viewport = painter.viewport()
        painter.scale(
            viewport.width() / page_width_mm,
            viewport.height() / page_height_mm,
        )
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(QRectF(0, 0, page_width_mm, page_height_mm), QColor("#ffffff"))

        painter.setPen(QPen(QColor("#111111"), 0.25))
        title_font = QFont("Arial")
        title_font.setPointSizeF(14)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.drawText(QRectF(15, 12, 180, 9), Qt.AlignmentFlag.AlignLeft, "DOTPART — PRINTER CALIBRATION")

        body_font = QFont("Arial")
        body_font.setPointSizeF(8)
        painter.setFont(body_font)
        instructions = (
            "Print at 100% / Actual Size. Disable Fit to Page, Shrink or Scale to Fit.",
            "Measure the two long ruler lines with a physical ruler. Each must be exactly 100 mm.",
            "The square below must measure exactly 20 × 20 mm. Do not use this PDF as a label sheet.",
        )
        for index, instruction in enumerate(instructions):
            painter.drawText(
                QRectF(15, 25 + index * 6, 180, 5),
                Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextSingleLine,
                instruction,
            )

        # Horizontal ruler
        x0, y0 = 25.0, 65.0
        painter.setPen(QPen(QColor("#111111"), 0.25))
        painter.drawLine(x0, y0, x0 + length_mm, y0)
        painter.drawLine(x0, y0 - 4, x0, y0 + 4)
        painter.drawLine(x0 + length_mm, y0 - 4, x0 + length_mm, y0 + 4)
        for position, height in ticks:
            x = x0 + position
            painter.drawLine(x, y0, x, y0 - height)
            if position % 10 == 0:
                painter.drawText(
                    QRectF(x - 4, y0 + 2, 8, 4),
                    Qt.AlignmentFlag.AlignHCenter,
                    str(position),
                )
        painter.drawText(
            QRectF(x0, y0 - 13, length_mm, 5),
            Qt.AlignmentFlag.AlignLeft,
            "HORIZONTAL — 100 mm",
        )

        # Vertical ruler
        x1, y1 = 25.0, 95.0
        painter.drawLine(x1, y1, x1, y1 + length_mm)
        painter.drawLine(x1 - 4, y1, x1 + 4, y1)
        painter.drawLine(x1 - 4, y1 + length_mm, x1 + 4, y1 + length_mm)
        for position, height in ticks:
            y = y1 + position
            painter.drawLine(x1, y, x1 + height, y)
            if position % 10 == 0:
                painter.drawText(
                    QRectF(x1 - 14, y - 2, 10, 4),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(position),
                )
        painter.save()
        painter.translate(x1 + 18, y1 + length_mm / 2)
        painter.rotate(90)
        painter.drawText(
            QRectF(-length_mm / 2, -3, length_mm, 5),
            Qt.AlignmentFlag.AlignHCenter,
            "VERTICAL — 100 mm",
        )
        painter.restore()

        # Exact square used to verify both axes independently.
        square_x, square_y, square_size = 75.0, 100.0, 20.0
        painter.drawRect(QRectF(square_x, square_y, square_size, square_size))
        painter.drawText(
            QRectF(square_x - 8, square_y + square_size + 3, 36, 5),
            Qt.AlignmentFlag.AlignHCenter,
            "20 × 20 mm",
        )

        painter.setPen(QPen(QColor("#777777"), 0.15))
        painter.drawLine(15, 275, 195, 275)
        painter.drawText(
            QRectF(15, 278, 180, 6),
            Qt.AlignmentFlag.AlignLeft,
            "Dotpart Label Studio — calibration sheet — version 1",
        )
    finally:
        painter.end()
