from __future__ import annotations

from typing import ClassVar

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QVBoxLayout,
    QSpinBox,
)

from dotpart.printing.sheet import SheetLayout


class SheetSetupDialog(QDialog):
    """Edit a custom physical sheet, margins, gaps and optional grid overrides."""

    PRESETS: ClassVar[dict[str, tuple[float, float] | None]] = {
        "A4 عمودی": (210.0, 297.0),
        "A4 افقی": (297.0, 210.0),
        "A5 عمودی": (148.0, 210.0),
        "A5 افقی": (210.0, 148.0),
        "Letter": (215.9, 279.4),
        "Legal": (215.9, 355.6),
        "Custom": None,
    }

    def __init__(self, layout: SheetLayout, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("تنظیم کاغذ و چیدمان")
        self.setMinimumWidth(420)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._layout = layout

        root = QVBoxLayout(self)
        page_group = QGroupBox("اندازه صفحه")
        page_form = QFormLayout(page_group)

        self.preset = QComboBox()
        for name in self.PRESETS:
            self.preset.addItem(name)
        self.preset.currentTextChanged.connect(self._apply_preset)
        page_form.addRow("اندازه استاندارد:", self.preset)

        self.page_width = self._mm_spin(5, 1000, layout.page_width_mm)
        self.page_height = self._mm_spin(5, 1000, layout.page_height_mm)
        page_form.addRow("عرض صفحه:", self.page_width)
        page_form.addRow("ارتفاع صفحه:", self.page_height)
        root.addWidget(page_group)

        margins_group = QGroupBox("حاشیه‌ها و فاصله لیبل‌ها")
        margins_form = QFormLayout(margins_group)
        self.margin_left = self._mm_spin(0, 100, layout.margin_left_mm)
        self.margin_top = self._mm_spin(0, 100, layout.margin_top_mm)
        self.margin_right = self._mm_spin(0, 100, layout.margin_right_mm)
        self.margin_bottom = self._mm_spin(0, 100, layout.margin_bottom_mm)
        self.gap_x = self._mm_spin(0, 100, layout.gap_x_mm)
        self.gap_y = self._mm_spin(0, 100, layout.gap_y_mm)
        margins_form.addRow("حاشیه چپ:", self.margin_left)
        margins_form.addRow("حاشیه بالا:", self.margin_top)
        margins_form.addRow("حاشیه راست:", self.margin_right)
        margins_form.addRow("حاشیه پایین:", self.margin_bottom)
        margins_form.addRow("فاصله افقی:", self.gap_x)
        margins_form.addRow("فاصله عمودی:", self.gap_y)
        root.addWidget(margins_group)

        grid_group = QGroupBox("تعداد ردیف و ستون")
        grid_form = QFormLayout(grid_group)
        self.columns = self._integer_spin(layout.columns)
        self.rows = self._integer_spin(layout.rows)
        grid_form.addRow("ستون (۰ = خودکار):", self.columns)
        grid_form.addRow("ردیف (۰ = خودکار):", self.rows)
        root.addWidget(grid_group)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self._validate_and_accept)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        self._select_current_preset()

    @staticmethod
    def _mm_spin(minimum: float, maximum: float, value: float) -> QDoubleSpinBox:
        control = QDoubleSpinBox()
        control.setRange(minimum, maximum)
        control.setDecimals(2)
        control.setSingleStep(0.5)
        control.setSuffix(" mm")
        control.setValue(value)
        return control

    @staticmethod
    def _integer_spin(value: int) -> QSpinBox:
        control = QSpinBox()
        control.setRange(0, 100)
        control.setValue(value)
        return control

    def _select_current_preset(self) -> None:
        size = (self._layout.page_width_mm, self._layout.page_height_mm)
        for name, dimensions in self.PRESETS.items():
            if dimensions == size:
                self.preset.setCurrentText(name)
                return
        self.preset.setCurrentText("Custom")

    def _apply_preset(self, name: str) -> None:
        dimensions = self.PRESETS.get(name)
        if dimensions is None:
            return
        self.page_width.setValue(dimensions[0])
        self.page_height.setValue(dimensions[1])

    def to_layout(self) -> SheetLayout:
        return SheetLayout(
            page_width_mm=self.page_width.value(),
            page_height_mm=self.page_height.value(),
            margin_left_mm=self.margin_left.value(),
            margin_top_mm=self.margin_top.value(),
            margin_right_mm=self.margin_right.value(),
            margin_bottom_mm=self.margin_bottom.value(),
            gap_x_mm=self.gap_x.value(),
            gap_y_mm=self.gap_y.value(),
            columns=self.columns.value(),
            rows=self.rows.value(),
        )

    def _validate_and_accept(self) -> None:
        try:
            self.to_layout().validate()
        except ValueError as exc:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(self, "تنظیم کاغذ", str(exc))
            return
        self.accept()
