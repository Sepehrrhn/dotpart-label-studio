from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
)

from dotpart.templates.bindings import resolve_template_text
from dotpart.templates.models import LabelElement, LabelTemplate


class LabelCanvas(QGraphicsView):
    """Draggable element canvas; all emitted geometry is converted back to millimetres."""

    SCALE = 5.0
    selection_changed = Signal(str)
    geometry_changed = Signal(str, float, float, float, float)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._items: dict[str, QGraphicsRectItem] = {}
        self._template: LabelTemplate | None = None
        self._suppress_selection_signal = False
        self.setBackgroundBrush(QBrush(QColor("#eef1f5")))
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self._scene.selectionChanged.connect(self._on_selection_changed)

    def set_template(self, template: LabelTemplate, sample_data: dict[str, Any]) -> None:
        self._template = template
        self._items.clear()
        self._scene.clear()

        width = template.width_mm * self.SCALE
        height = template.height_mm * self.SCALE
        background = self._scene.addRect(
            QRectF(0, 0, width, height),
            QPen(QColor("#8290a3"), 1.0),
            QBrush(QColor(template.background)),
        )
        background.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        background.setZValue(-100)

        for element in template.elements:
            self._add_element(element, sample_data)

        self._scene.setSceneRect(QRectF(0, 0, width, height))
        self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def _add_element(self, element: LabelElement, sample_data: dict[str, Any]) -> None:
        rect = QRectF(
            0,
            0,
            element.width_mm * self.SCALE,
            element.height_mm * self.SCALE,
        )
        item = QGraphicsRectItem(rect)
        item.setPos(element.x_mm * self.SCALE, element.y_mm * self.SCALE)
        item.setRotation(element.rotation_deg)
        item.setData(0, element.element_id)
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

        fill = QColor(element.fill_color)
        if element.element_type == "line" or element.fill_color.lower() == "transparent":
            item.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        else:
            item.setBrush(QBrush(fill))
        border = QColor(element.border_color)
        item.setPen(QPen(border, max(0.7, element.border_width_mm * self.SCALE)))
        self._scene.addItem(item)
        self._items[element.element_id] = item

        if element.element_type == "image" and element.image_path:
            pixmap = QPixmap(element.image_path)
            if not pixmap.isNull():
                child = QGraphicsPixmapItem(pixmap, item)
                child.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
                child.setTransform(
                    QTransform.fromScale(
                        rect.width() / max(1, pixmap.width()),
                        rect.height() / max(1, pixmap.height()),
                    )
                )
                return

        if element.element_type == "text":
            text = (
                str(sample_data.get(element.field, ""))
                if element.field
                else resolve_template_text(element.text, sample_data)
            )
        elif element.element_type == "qrcode":
            text = "[ QR ]"
        elif element.element_type == "barcode":
            text = "[ BARCODE ]"
        elif element.element_type == "image":
            text = "[ IMAGE ]"
        else:
            text = element.element_type.upper()

        child = QGraphicsTextItem(text, item)
        child.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        font = QFont(element.font_family)
        font.setPointSizeF(max(4.0, element.font_size_pt * 0.75))
        font.setBold(element.bold)
        child.setFont(font)
        child.setDefaultTextColor(QColor(element.text_color))
        child.setTextWidth(max(5.0, rect.width() - 3.0))
        child.setPos(1.5, 1.0)

    def update_element(self, element: LabelElement, sample_data: dict[str, Any]) -> None:
        self._suppress_selection_signal = True
        try:
            old_item = self._items.get(element.element_id)
            was_selected = old_item is not None and old_item.isSelected()
            if old_item is not None:
                self._scene.removeItem(old_item)
                del self._items[element.element_id]
            self._add_element(element, sample_data)
            self._items[element.element_id].setSelected(was_selected)
        finally:
            self._suppress_selection_signal = False

    def select_element(self, element_id: str) -> None:
        for item in self._items.values():
            item.setSelected(item.data(0) == element_id)

    def selected_element_id(self) -> str | None:
        for item in self._scene.selectedItems():
            value = item.data(0)
            if value:
                return str(value)
        return None

    def _on_selection_changed(self) -> None:
        if self._suppress_selection_signal:
            return
        selected = self.selected_element_id()
        if selected:
            self.selection_changed.emit(selected)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        element_id = self.selected_element_id()
        if not element_id:
            return
        item = self._items.get(element_id)
        if item is None:
            return
        rect = item.rect()
        if self._template is not None:
            max_x = max(0.0, self._template.width_mm - rect.width() / self.SCALE)
            max_y = max(0.0, self._template.height_mm - rect.height() / self.SCALE)
            x_mm = min(max(0.0, item.pos().x() / self.SCALE), max_x)
            y_mm = min(max(0.0, item.pos().y() / self.SCALE), max_y)
            item.setPos(x_mm * self.SCALE, y_mm * self.SCALE)
        else:
            x_mm = item.pos().x() / self.SCALE
            y_mm = item.pos().y() / self.SCALE
        self.geometry_changed.emit(
            element_id,
            x_mm,
            y_mm,
            rect.width() / self.SCALE,
            rect.height() / self.SCALE,
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._scene.sceneRect().isEmpty():
            self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
