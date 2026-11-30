from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)

from dotpart.printing.profiles import PrinterCalibration


class PrinterCalibrationDialog(QDialog):
    """Calibrate one printer from physical measurements of the 100 mm test rulers."""

    TARGET_LENGTH_MM = 100.0

    def __init__(
        self,
        printer_name: str,
        current: PrinterCalibration,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("کالیبراسیون چاپگر")
        self.setMinimumWidth(440)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.printer_name = printer_name
        self.current = current

        root = QVBoxLayout(self)
        title = QLabel(f"چاپگر انتخاب‌شده: {printer_name}")
        title.setWordWrap(True)
        root.addWidget(title)

        instructions = QLabel(
            "ابتدا برگه کالیبراسیون دات‌پارت را با گزینه Actual Size یا 100% چاپ کنید. "
            "طول واقعی خط‌کش افقی و عمودی 100 میلی‌متری را با خط‌کش اندازه بگیرید "
            "و نتیجه را وارد کنید. نرم‌افزار ضریب اصلاح هر محور را محاسبه می‌کند."
        )
        instructions.setWordWrap(True)
        root.addWidget(instructions)

        form = QFormLayout()
        self.measured_x = self._measurement(
            self.TARGET_LENGTH_MM / current.scale_x
        )
        self.measured_y = self._measurement(
            self.TARGET_LENGTH_MM / current.scale_y
        )
        self.offset_x = self._offset(current.offset_x_mm)
        self.offset_y = self._offset(current.offset_y_mm)

        form.addRow("اندازه واقعی خط افقی:", self.measured_x)
        form.addRow("اندازه واقعی خط عمودی:", self.measured_y)
        form.addRow("اصلاح جابه‌جایی X:", self.offset_x)
        form.addRow("اصلاح جابه‌جایی Y:", self.offset_y)
        root.addLayout(form)

        self.preview = QLabel()
        self.preview.setWordWrap(True)
        root.addWidget(self.preview)
        for control in (self.measured_x, self.measured_y, self.offset_x, self.offset_y):
            control.valueChanged.connect(self._update_preview)
        self._update_preview()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    @staticmethod
    def _measurement(value: float) -> QDoubleSpinBox:
        control = QDoubleSpinBox()
        control.setRange(50.0, 150.0)
        control.setDecimals(2)
        control.setSingleStep(0.1)
        control.setSuffix(" mm")
        control.setValue(value)
        return control

    @staticmethod
    def _offset(value: float) -> QDoubleSpinBox:
        control = QDoubleSpinBox()
        control.setRange(-30.0, 30.0)
        control.setDecimals(2)
        control.setSingleStep(0.1)
        control.setSuffix(" mm")
        control.setValue(value)
        return control

    def to_profile(self) -> PrinterCalibration:
        return PrinterCalibration.from_measured_rulers(
            self.printer_name,
            measured_x_mm=self.measured_x.value(),
            measured_y_mm=self.measured_y.value(),
            target_length_mm=self.TARGET_LENGTH_MM,
            offset_x_mm=self.offset_x.value(),
            offset_y_mm=self.offset_y.value(),
        )

    def _update_preview(self, *_args: object) -> None:
        try:
            profile = self.to_profile()
            self.preview.setText(
                f"ضریب اصلاح افقی: {profile.scale_x_percent:.3f}%   |   "
                f"ضریب اصلاح عمودی: {profile.scale_y_percent:.3f}%"
            )
        except ValueError as exc:
            self.preview.setText(str(exc))

    def _validate_and_accept(self) -> None:
        try:
            self.to_profile().validate()
        except ValueError as exc:
            QMessageBox.warning(self, "مقادیر کالیبراسیون", str(exc))
            return
        self.accept()
