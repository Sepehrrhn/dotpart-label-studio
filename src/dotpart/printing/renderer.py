from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from dotpart.printing.sheet import SheetLayout
from dotpart.templates.bindings import resolve_template_text
from dotpart.templates.models import LabelElement, LabelTemplate


class LabelRenderer:
    """One physical-unit renderer shared by preview, PDF and printer output."""

    def render_template(
        self,
        painter: Any,
        template: LabelTemplate,
        data: dict[str, Any],
        target_rect: Any,
    ) -> None:
        """Draw one label into target_rect, preserving the template's aspect ratio."""
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QImage, QPen

        template.validate()
        painter.save()
        painter.translate(target_rect.x(), target_rect.y())
        painter.scale(
            target_rect.width() / template.width_mm,
            target_rect.height() / template.height_mm,
        )
        painter.setRenderHint(painter.RenderHint.Antialiasing, True)
        painter.fillRect(
            QRectF(0, 0, template.width_mm, template.height_mm),
            QColor(template.background),
        )

        for element in template.elements:
            if not element.visible:
                continue
            self._render_element(painter, element, data, QRectF)

        painter.restore()

    def _render_element(self, painter: Any, element: LabelElement, data: dict[str, Any], rect_type: Any) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QFont, QImage, QPen

        rect = rect_type(
            element.x_mm, element.y_mm, element.width_mm, element.height_mm
        )
        painter.save()
        if element.rotation_deg:
            painter.translate(rect.center())
            painter.rotate(element.rotation_deg)
            painter.translate(-rect.center())

        fill = QColor(element.fill_color)
        if fill.isValid() and element.fill_color.lower() != "transparent":
            painter.fillRect(rect, fill)

        if element.border_width_mm > 0:
            border = QColor(element.border_color)
            if border.isValid():
                painter.setPen(QPen(border, element.border_width_mm))
                painter.drawRect(rect)

        if element.element_type == "line":
            color = QColor(element.border_color)
            painter.setPen(QPen(color, max(element.border_width_mm, 0.2)))
            painter.drawLine(rect.topLeft(), rect.bottomRight())
        elif element.element_type == "text":
            self._draw_text(painter, element, data, rect, QFont, QColor, QPen, Qt)
        elif element.element_type == "qrcode":
            self._draw_qr(painter, element, data, rect, QImage)
        elif element.element_type == "barcode":
            self._draw_barcode(painter, element, data, rect, QImage)
        elif element.element_type == "image":
            if element.image_path:
                image = QImage(str(Path(element.image_path)))
                if not image.isNull():
                    painter.drawImage(rect, image)
        elif element.element_type == "rect":
            pass

        painter.restore()

    @staticmethod
    def _draw_text(
        painter: Any,
        element: LabelElement,
        data: dict[str, Any],
        rect: Any,
        font_type: Any,
        color_type: Any,
        pen_type: Any,
        qt: Any,
    ) -> None:
        from PySide6.QtCore import Qt

        value = resolve_template_text(element.text, data)
        if element.field:
            value = str(data.get(element.field, ""))
        font = font_type(element.font_family)
        font.setPointSizeF(element.font_size_pt)
        font.setBold(element.bold)
        painter.setFont(font)
        painter.setPen(pen_type(color_type(element.text_color)))

        horizontal = {
            "left": int(qt.AlignmentFlag.AlignLeft),
            "center": int(qt.AlignmentFlag.AlignHCenter),
            "right": int(qt.AlignmentFlag.AlignRight),
        }[element.alignment]
        flags = horizontal | int(qt.AlignmentFlag.AlignVCenter) | int(qt.TextFlag.TextWordWrap)
        inner = rect.adjusted(0.25, 0.1, -0.25, -0.1)
        painter.drawText(inner, flags, value)

    @staticmethod
    def _draw_qr(painter: Any, element: LabelElement, data: dict[str, Any], rect: Any, image_type: Any) -> None:
        value = str(data.get(element.field, "")) if element.field else resolve_template_text(element.text, data)
        if not value:
            return

        import segno

        buffer = io.BytesIO()
        qr = segno.make(value, error=element.qr_error, micro=False)
        qr.save(
            buffer,
            kind="png",
            scale=8,
            border=0,
            dark=element.text_color,
            light=element.fill_color if element.fill_color.lower() != "transparent" else "#ffffff",
        )
        image = image_type()
        if image.loadFromData(buffer.getvalue()):
            painter.drawImage(rect, image)

    @staticmethod
    def _draw_barcode(
        painter: Any, element: LabelElement, data: dict[str, Any], rect: Any, image_type: Any
    ) -> None:
        value = str(data.get(element.field, "")) if element.field else resolve_template_text(element.text, data)
        if not value:
            return

        import barcode
        from barcode.writer import ImageWriter

        barcode_class = barcode.get_barcode_class(element.barcode_type)
        symbol = barcode_class(value, writer=ImageWriter())
        buffer = io.BytesIO()
        symbol.write(
            buffer,
            options={
                "module_width": 0.18,
                "module_height": 8.0,
                "quiet_zone": 1.0,
                "write_text": False,
                "background": element.fill_color,
                "foreground": element.text_color,
            },
        )
        image = image_type()
        if image.loadFromData(buffer.getvalue()):
            painter.drawImage(rect, image)

    def render_sheet(
        self,
        painter: Any,
        template: LabelTemplate,
        records: list[dict[str, Any]],
        layout: SheetLayout,
        page_rect: Any,
    ) -> int:
        """Render as many records as fit on one physical sheet; return rendered count."""
        from PySide6.QtCore import QRectF

        template.validate()
        columns, rows = layout.fit_grid(template.width_mm, template.height_mm)
        capacity = columns * rows
        count = min(len(records), capacity)
        painter.save()
        painter.translate(page_rect.x(), page_rect.y())
        painter.scale(
            page_rect.width() / layout.page_width_mm,
            page_rect.height() / layout.page_height_mm,
        )
        for index in range(count):
            x, y, width, height = layout.cell_rect(
                index, template.width_mm, template.height_mm
            )
            target = QRectF(x, y, width, height)
            self.render_template(painter, template, records[index], target)
        painter.restore()
        return count
