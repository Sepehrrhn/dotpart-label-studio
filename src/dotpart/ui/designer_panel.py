from __future__ import annotations

from typing import Any

from PySide6.QtGui import QFont
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrinterInfo
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dotpart.database import BoardRepository
from dotpart.printing import (
    PrinterProfileRepository,
    SheetLayout,
    configure_printer,
    export_calibration_pdf,
    export_sheet_pdf,
    print_sheet,
)
from dotpart.templates import LabelElement, LabelTemplate, TemplateRepository
from dotpart.templates.presets import create_default_board_template
from dotpart.ui.designer_canvas import LabelCanvas
from dotpart.ui.print_records_dialog import PrintRecordsDialog
from dotpart.ui.printer_calibration_dialog import PrinterCalibrationDialog
from dotpart.ui.sheet_setup_dialog import SheetSetupDialog

_SAMPLE_DATA: dict[str, Any] = {
    "device_name": "iPhone 14 Pro",
    "model_number": "A2890",
    "part_number": "MQ0X3LL/A",
    "region_code": "LL/A",
    "capacity_gb": "256GB",
    "imei": "351234567890123",
    "serial_number": "F2L000000000",
    "board_code": "DP-000125",
    "ecid": "123456789",
}


def _spin(minimum: float, maximum: float, value: float, suffix: str = " mm") -> QDoubleSpinBox:
    control = QDoubleSpinBox()
    control.setRange(minimum, maximum)
    control.setDecimals(2)
    control.setSingleStep(0.25)
    control.setValue(value)
    control.setSuffix(suffix)
    return control


class LabelDesignerPanel(QWidget):
    """Initial visual label editor with reusable JSON templates and print/PDF actions."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repository = TemplateRepository()
        self.board_repository = BoardRepository()
        self.printer_profiles = PrinterProfileRepository()
        self.sheet_layout = SheetLayout()
        self.selected_board_ids: list[int] = []
        self.template: LabelTemplate | None = None
        self._loading = False
        self._ensure_default_template()
        self._build_ui()
        self._load_template_list()

    def _ensure_default_template(self) -> None:
        if not self.repository.list_templates():
            self.repository.save(create_default_board_template())

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        toolbar = QHBoxLayout()
        heading = QLabel("طراح قالب لیبل")
        heading.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        toolbar.addWidget(heading)
        toolbar.addStretch(1)

        self.template_name_edit = QLineEdit()
        self.template_name_edit.setPlaceholderText("نام قالب")
        self.template_name_edit.setMaximumWidth(170)
        self.template_name_edit.textChanged.connect(self._template_name_changed)
        toolbar.addWidget(self.template_name_edit)

        self.template_combo = QComboBox()
        self.template_combo.setMinimumWidth(210)
        self.template_combo.currentIndexChanged.connect(self._load_selected_template)
        toolbar.addWidget(self.template_combo)

        new_button = QPushButton("قالب جدید")
        new_button.clicked.connect(self.create_template)
        toolbar.addWidget(new_button)

        save_button = QPushButton("ذخیره قالب")
        save_button.clicked.connect(self.save_template)
        toolbar.addWidget(save_button)

        self.records_button = QPushButton("انتخاب بردها (۰)")
        self.records_button.clicked.connect(self.select_print_records)
        toolbar.addWidget(self.records_button)

        self.sheet_button = QPushButton("تنظیم کاغذ A4")
        self.sheet_button.clicked.connect(self.edit_sheet_layout)
        toolbar.addWidget(self.sheet_button)

        calibration_button = QPushButton("برگه کالیبراسیون")
        calibration_button.clicked.connect(self.export_calibration)
        toolbar.addWidget(calibration_button)

        printer_calibration_button = QPushButton("تنظیم چاپگر")
        printer_calibration_button.clicked.connect(self.calibrate_printer)
        toolbar.addWidget(printer_calibration_button)

        export_button = QPushButton("خروجی PDF")
        export_button.clicked.connect(self.export_pdf)
        toolbar.addWidget(export_button)

        print_button = QPushButton("چاپ")
        print_button.clicked.connect(self.print_current)
        toolbar.addWidget(print_button)
        root.addLayout(toolbar)

        body = QHBoxLayout()
        tools = QVBoxLayout()
        tools.setSpacing(6)
        tools.addWidget(QLabel("افزودن عنصر"))
        for label, element_type in (
            ("متن", "text"),
            ("QR Code", "qrcode"),
            ("بارکد", "barcode"),
            ("مستطیل", "rect"),
            ("خط", "line"),
        ):
            button = QPushButton(label)
            button.clicked.connect(
                lambda _checked=False, kind=element_type: self.add_element(kind)
            )
            tools.addWidget(button)
        image_button = QPushButton("افزودن تصویر / لوگو")
        image_button.clicked.connect(self.add_image)
        tools.addWidget(image_button)
        tools.addSpacing(14)
        self.delete_element_button = QPushButton("حذف عنصر انتخاب‌شده")
        self.delete_element_button.clicked.connect(self.delete_selected_element)
        tools.addWidget(self.delete_element_button)
        tools.addStretch(1)
        body.addLayout(tools, 0)

        self.canvas = LabelCanvas()
        self.canvas.setMinimumSize(420, 400)
        self.canvas.selection_changed.connect(self._selection_changed)
        self.canvas.geometry_changed.connect(self._geometry_changed)
        body.addWidget(self.canvas, 1)

        properties = QVBoxLayout()
        page_group = QGroupBox("اندازه فیزیکی قالب")
        page_form = QFormLayout(page_group)
        self.page_width = _spin(5, 500, 30)
        self.page_height = _spin(5, 500, 20)
        self.page_width.valueChanged.connect(self._page_size_changed)
        self.page_height.valueChanged.connect(self._page_size_changed)
        page_form.addRow("عرض:", self.page_width)
        page_form.addRow("ارتفاع:", self.page_height)
        properties.addWidget(page_group)

        element_group = QGroupBox("ویژگی‌های عنصر")
        element_form = QFormLayout(element_group)
        self.element_type_label = QLabel("عنصری انتخاب نشده است")
        self.element_text = QLineEdit()
        self.element_field = QLineEdit()
        self.element_x = _spin(0, 500, 1)
        self.element_y = _spin(0, 500, 1)
        self.element_width = _spin(0.1, 500, 10)
        self.element_height = _spin(0.1, 500, 4)
        self.font_size = _spin(1, 200, 7, " pt")
        self.rotation = _spin(-360, 360, 0, "°")
        self.border_width = _spin(0, 10, 0, " mm")
        self.font_family = QFontComboBox()
        self.text_color = QLineEdit("#111111")
        self.fill_color = QLineEdit("#ffffff")
        self.bold = QCheckBox("ضخیم")
        self.alignment = QComboBox()
        self.alignment.addItem("چپ", "left")
        self.alignment.addItem("وسط", "center")
        self.alignment.addItem("راست", "right")

        element_form.addRow("نوع:", self.element_type_label)
        element_form.addRow("متن / الگو:", self.element_text)
        element_form.addRow("فیلد داده:", self.element_field)
        element_form.addRow("موقعیت X:", self.element_x)
        element_form.addRow("موقعیت Y:", self.element_y)
        element_form.addRow("عرض:", self.element_width)
        element_form.addRow("ارتفاع:", self.element_height)
        element_form.addRow("اندازه فونت:", self.font_size)
        element_form.addRow("نوع فونت:", self.font_family)
        element_form.addRow("چرخش:", self.rotation)
        element_form.addRow("ضخامت کادر:", self.border_width)
        element_form.addRow("رنگ متن:", self.text_color)
        element_form.addRow("رنگ زمینه:", self.fill_color)
        element_form.addRow("", self.bold)
        element_form.addRow("تراز متن:", self.alignment)
        properties.addWidget(element_group)

        self.status = QLabel("تغییرات قالب تا زمان ذخیره در فایل ثبت نمی‌شوند.")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: #586477;")
        properties.addWidget(self.status)
        properties.addStretch(1)
        body.addLayout(properties, 0)
        root.addLayout(body, 1)

        for control in (
            self.element_text,
            self.element_field,
            self.text_color,
            self.fill_color,
        ):
            control.textChanged.connect(self._apply_element_properties)
        for control in (
            self.element_x,
            self.element_y,
            self.element_width,
            self.element_height,
            self.font_size,
            self.rotation,
            self.border_width,
        ):
            control.valueChanged.connect(self._apply_element_properties)
        self.font_family.currentFontChanged.connect(self._apply_element_properties)
        self.bold.toggled.connect(self._apply_element_properties)
        self.alignment.currentIndexChanged.connect(self._apply_element_properties)

        self.setStyleSheet("""
            QWidget { color: #172033; }
            QLineEdit, QComboBox, QDoubleSpinBox {
                padding: 6px; border: 1px solid #dce1e8; border-radius: 6px; background: white;
            }
            QGroupBox {
                font-weight: 600; border: 1px solid #dce1e8; border-radius: 8px;
                margin-top: 8px; padding-top: 8px;
            }
            QGroupBox::title { subcontrol-origin: margin; right: 10px; padding: 0 5px; }
            QPushButton {
                padding: 7px 10px; border: 0; border-radius: 6px; background: #172b4d; color: white;
            }
            QPushButton:hover { background: #263f66; }
        """)

    def _load_template_list(self, selected_id: str | None = None) -> None:
        self._loading = True
        self.template_combo.clear()
        templates = self.repository.list_templates()
        for template in templates:
            self.template_combo.addItem(template.name, template.template_id)
        if selected_id:
            index = self.template_combo.findData(selected_id)
            if index >= 0:
                self.template_combo.setCurrentIndex(index)
        elif self.template_combo.count():
            self.template_combo.setCurrentIndex(0)
        self._loading = False
        self._load_selected_template()

    def _load_selected_template(self, _index: int = -1) -> None:
        if self._loading:
            return
        template_id = self.template_combo.currentData()
        if not template_id:
            return
        try:
            self.template = self.repository.load(str(template_id))
        except Exception as exc:  # noqa: BLE001 - malformed user templates are reported in the editor
            QMessageBox.warning(
                self, "بارگذاری قالب", f"قالب بارگذاری نشد: {type(exc).__name__}: {exc}"
            )
            return

        self._loading = True
        self.template_name_edit.setText(self.template.name)
        self.page_width.setValue(self.template.width_mm)
        self.page_height.setValue(self.template.height_mm)
        self._loading = False
        self.canvas.set_template(self.template, _SAMPLE_DATA)
        self._selection_changed("")

    def _template_name_changed(self, name: str) -> None:
        if not self._loading and self.template is not None and name.strip():
            self.template.name = name.strip()

    def create_template(self) -> None:
        name, accepted = QInputDialog.getText(
            self, "قالب جدید", "نام قالب را وارد کنید:", text="قالب جدید"
        )
        if not accepted or not name.strip():
            return
        template = LabelTemplate(name=name.strip())
        self.repository.save(template)
        self._load_template_list(template.template_id)
        self.status.setText(f"قالب «{template.name}» ساخته شد.")

    def save_template(self) -> None:
        if self.template is None:
            return
        try:
            self.template.validate()
            self.repository.save(self.template)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(
                self, "ذخیره قالب", f"قالب ذخیره نشد: {type(exc).__name__}: {exc}"
            )
            return
        index = self.template_combo.currentIndex()
        if index >= 0:
            self.template_combo.setItemText(index, self.template.name)
        self.status.setText(f"قالب «{self.template.name}» ذخیره شد.")

    def add_element(self, element_type: str) -> None:
        if self.template is None:
            return
        width = min(16.0, self.template.width_mm - 2.0)
        height = min(4.0, self.template.height_mm - 2.0)
        offset = (len(self.template.elements) % 4) * 0.5
        element = LabelElement(
            element_type=element_type,
            x_mm=min(1.0 + offset, self.template.width_mm - width),
            y_mm=min(1.0 + len(self.template.elements) * 3.0, self.template.height_mm - height),
            width_mm=width,
            height_mm=height,
            text="متن جدید" if element_type == "text" else "",
            field="imei" if element_type in {"qrcode", "barcode"} else None,
            border_width_mm=0.2 if element_type in {"rect", "line"} else 0,
            fill_color="transparent" if element_type in {"text", "line"} else "#ffffff",
        )
        try:
            element.validate(self.template.width_mm, self.template.height_mm)
        except ValueError as exc:
            QMessageBox.information(self, "افزودن عنصر", str(exc))
            return
        self.template.elements.append(element)
        self.canvas.set_template(self.template, _SAMPLE_DATA)
        self.canvas.select_element(element.element_id)
        self._selection_changed(element.element_id)

    def add_image(self) -> None:
        if self.template is None:
            return
        source_path, _ = QFileDialog.getOpenFileName(
            self,
            "انتخاب تصویر یا لوگو",
            "",
            "Image files (*.png *.jpg *.jpeg *.bmp *.webp *.gif)",
        )
        if not source_path:
            return
        try:
            stored_path = self.repository.import_image(
                self.template.template_id, source_path
            )
        except Exception as exc:  # noqa: BLE001 - display asset import failures
            QMessageBox.warning(
                self, "افزودن تصویر", f"تصویر وارد نشد: {type(exc).__name__}: {exc}"
            )
            return

        width = min(9.0, self.template.width_mm - 2.0)
        height = min(7.0, self.template.height_mm - 2.0)
        element = LabelElement(
            element_type="image",
            x_mm=max(1.0, self.template.width_mm - width - 1.0),
            y_mm=1.0,
            width_mm=width,
            height_mm=height,
            image_path=stored_path,
            fill_color="transparent",
        )
        try:
            element.validate(self.template.width_mm, self.template.height_mm)
        except ValueError as exc:
            QMessageBox.information(self, "افزودن تصویر", str(exc))
            return
        self.template.elements.append(element)
        self.canvas.set_template(self.template, _SAMPLE_DATA)
        self.canvas.select_element(element.element_id)
        self._selection_changed(element.element_id)
        self.status.setText("تصویر به دارایی‌های قالب کپی شد؛ برای ثبت نهایی قالب را ذخیره کنید.")

    def delete_selected_element(self) -> None:
        if self.template is None:
            return
        element_id = self.canvas.selected_element_id()
        if not element_id:
            return
        self.template.elements = [
            element for element in self.template.elements
            if element.element_id != element_id
        ]
        self.canvas.set_template(self.template, _SAMPLE_DATA)
        self._selection_changed("")

    def _selected_element(self) -> LabelElement | None:
        if self.template is None:
            return None
        element_id = self.canvas.selected_element_id()
        if not element_id:
            return None
        return next(
            (element for element in self.template.elements if element.element_id == element_id),
            None,
        )

    def _selection_changed(self, element_id: str) -> None:
        if self.template is None or not element_id:
            self._loading = True
            self.element_type_label.setText("عنصری انتخاب نشده است")
            self.element_text.clear()
            self.element_field.clear()
            self._loading = False
            return
        element = next(
            (item for item in self.template.elements if item.element_id == element_id),
            None,
        )
        if element is None:
            return
        self._loading = True
        self.element_type_label.setText(element.element_type)
        self.element_text.setText(element.text)
        self.element_field.setText(element.field or "")
        self.element_x.setValue(element.x_mm)
        self.element_y.setValue(element.y_mm)
        self.element_width.setValue(element.width_mm)
        self.element_height.setValue(element.height_mm)
        self.font_size.setValue(element.font_size_pt)
        self.font_family.setCurrentFont(QFont(element.font_family))
        self.rotation.setValue(element.rotation_deg)
        self.border_width.setValue(element.border_width_mm)
        self.text_color.setText(element.text_color)
        self.fill_color.setText(element.fill_color)
        self.bold.setChecked(element.bold)
        index = self.alignment.findData(element.alignment)
        self.alignment.setCurrentIndex(max(0, index))
        self._loading = False

    def _apply_element_properties(self, *_args: object) -> None:
        if self._loading:
            return
        element = self._selected_element()
        if element is None or self.template is None:
            return
        element.text = self.element_text.text()
        element.field = self.element_field.text().strip() or None
        element.x_mm = self.element_x.value()
        element.y_mm = self.element_y.value()
        element.width_mm = self.element_width.value()
        element.height_mm = self.element_height.value()
        element.font_size_pt = self.font_size.value()
        element.font_family = self.font_family.currentFont().family()
        element.rotation_deg = self.rotation.value()
        element.border_width_mm = self.border_width.value()
        element.text_color = self.text_color.text().strip() or "#111111"
        element.fill_color = self.fill_color.text().strip() or "#ffffff"
        element.bold = self.bold.isChecked()
        element.alignment = str(self.alignment.currentData() or "left")
        try:
            element.validate(self.template.width_mm, self.template.height_mm)
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.canvas.update_element(element, _SAMPLE_DATA)
        self.canvas.select_element(element.element_id)
        self.status.setText("تغییرات عنصر اعمال شد؛ برای ثبت دائمی قالب را ذخیره کنید.")

    def _geometry_changed(
        self, element_id: str, x_mm: float, y_mm: float, width_mm: float, height_mm: float
    ) -> None:
        if self.template is None:
            return
        element = next(
            (item for item in self.template.elements if item.element_id == element_id),
            None,
        )
        if element is None:
            return
        self._loading = True
        element.x_mm = x_mm
        element.y_mm = y_mm
        element.width_mm = width_mm
        element.height_mm = height_mm
        self.element_x.setValue(x_mm)
        self.element_y.setValue(y_mm)
        self._loading = False
        self.status.setText("موقعیت عنصر تغییر کرد؛ برای ثبت دائمی قالب را ذخیره کنید.")

    def _page_size_changed(self, *_args: object) -> None:
        if self._loading or self.template is None:
            return
        old_width, old_height = self.template.width_mm, self.template.height_mm
        self.template.width_mm = self.page_width.value()
        self.template.height_mm = self.page_height.value()
        try:
            self.template.validate()
        except ValueError as exc:
            self._loading = True
            self.page_width.setValue(old_width)
            self.page_height.setValue(old_height)
            self._loading = False
            QMessageBox.warning(self, "اندازه قالب", str(exc))
            return
        self.canvas.set_template(self.template, _SAMPLE_DATA)
        self._selection_changed("")

    def export_calibration(self) -> None:
        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "ذخیره برگه کالیبراسیون چاپگر",
            "dotpart-printer-calibration.pdf",
            "PDF files (*.pdf)",
        )
        if not output_path:
            return
        try:
            export_calibration_pdf(output_path, length_mm=100)
        except Exception as exc:  # noqa: BLE001 - report PDF and filesystem failures
            QMessageBox.critical(
                self,
                "کالیبراسیون چاپگر",
                f"برگه کالیبراسیون ساخته نشد: {type(exc).__name__}: {exc}",
            )
            return
        QMessageBox.information(
            self,
            "برگه کالیبراسیون آماده شد",
            "فایل PDF ساخته شد. هنگام چاپ، گزینه Actual Size یا 100% را انتخاب کنید و "
            "Fit to Page را خاموش بگذارید. سپس هر دو خط‌کش باید دقیقاً 100 میلی‌متر باشند.",
        )

    def calibrate_printer(self) -> None:
        available_printers = QPrinterInfo.availablePrinters()
        printer_names = [info.printerName().strip() for info in available_printers if info.printerName().strip()]
        if not printer_names:
            QMessageBox.information(
                self,
                "چاپگر پیدا نشد",
                "ویندوز هیچ چاپگر نصب‌شده‌ای گزارش نکرد. ابتدا چاپگر را در Windows اضافه کنید.",
            )
            return

        default_printer = QPrinterInfo.defaultPrinter().printerName().strip()
        initial_index = printer_names.index(default_printer) if default_printer in printer_names else 0
        selected_name, accepted = QInputDialog.getItem(
            self,
            "انتخاب چاپگر برای کالیبراسیون",
            "ابتدا برگه کالیبراسیون را با PDF Reader و گزینه Actual Size چاپ کنید. سپس چاپگر مربوط را انتخاب کنید:",
            printer_names,
            initial_index,
            False,
        )
        if not accepted or not selected_name:
            return

        printer_name = selected_name.strip()
        try:
            current = self.printer_profiles.load(printer_name)
        except Exception as exc:  # noqa: BLE001 - report invalid local profile
            QMessageBox.warning(
                self, "پروفایل چاپگر", f"پروفایل قبلی خوانده نشد: {type(exc).__name__}: {exc}"
            )
            return

        calibration_dialog = PrinterCalibrationDialog(printer_name, current, self)
        if calibration_dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            saved = self.printer_profiles.save(calibration_dialog.to_profile())
        except Exception as exc:  # noqa: BLE001 - report local profile write errors
            QMessageBox.critical(
                self, "ذخیره کالیبراسیون", f"پروفایل ذخیره نشد: {type(exc).__name__}: {exc}"
            )
            return
        self.status.setText(f"کالیبراسیون چاپگر «{printer_name}» ذخیره شد.")

    def select_print_records(self) -> None:
        try:
            records = self.board_repository.list_records(limit=5000)
        except Exception as exc:  # noqa: BLE001 - display inventory read errors
            QMessageBox.warning(
                self, "موجودی بردها", f"خواندن موجودی ناموفق بود: {type(exc).__name__}: {exc}"
            )
            return
        if not records:
            QMessageBox.information(
                self,
                "موجودی خالی است",
                "هنوز بردی در موجودی ثبت نشده است. ابتدا از تب شناسایی برد، یک برد را ثبت کنید.",
            )
            return

        dialog = PrintRecordsDialog(records, self.selected_board_ids, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.selected_board_ids = dialog.selected_ids()
        self.records_button.setText(f"انتخاب بردها ({len(self.selected_board_ids)})")
        self.status.setText(
            f"{len(self.selected_board_ids)} برد برای چاپ انتخاب شده است."
            if self.selected_board_ids
            else "هیچ بردی برای چاپ انتخاب نشده است."
        )

    def edit_sheet_layout(self) -> None:
        dialog = SheetSetupDialog(self.sheet_layout, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.sheet_layout = dialog.to_layout()
        self.sheet_button.setText(
            f"تنظیم کاغذ {self.sheet_layout.page_width_mm:g}×{self.sheet_layout.page_height_mm:g}"
        )
        self.status.setText("تنظیمات کاغذ و چیدمان برای چاپ بعدی اعمال شد.")

    def _selected_record_data(self) -> list[dict[str, str]]:
        if not self.selected_board_ids:
            return []
        records = self.board_repository.list_records(limit=5000)
        by_id = {record.id: record for record in records}
        return [
            by_id[board_id].to_template_data()
            for board_id in self.selected_board_ids
            if board_id in by_id
        ]

    def export_pdf(self) -> None:
        if self.template is None:
            return
        records = self._selected_record_data()
        if not records:
            QMessageBox.information(
                self,
                "انتخاب بردها",
                "برای خروجی PDF ابتدا از دکمه «انتخاب بردها» یک یا چند برد را انتخاب کنید.",
            )
            return
        output_path, _ = QFileDialog.getSaveFileName(
            self, "خروجی PDF", f"{self.template.template_id}.pdf", "PDF files (*.pdf)"
        )
        if not output_path:
            return
        try:
            count = export_sheet_pdf(
                output_path, self.template, records, self.sheet_layout
            )
            columns, rows = self.sheet_layout.fit_grid(
                self.template.width_mm, self.template.height_mm
            )
            pages = (len(records) + (columns * rows) - 1) // (columns * rows)
        except Exception as exc:  # noqa: BLE001 - report rendering and filesystem errors
            QMessageBox.critical(
                self, "ساخت PDF", f"خروجی PDF ساخته نشد: {type(exc).__name__}: {exc}"
            )
            return
        QMessageBox.information(
            self,
            "PDF آماده شد",
            f"{count} لیبل در {pages} صفحه ساخته شد.\\n{output_path}",
        )

    def print_current(self) -> None:
        if self.template is None:
            return
        records = self._selected_record_data()
        if not records:
            QMessageBox.information(
                self,
                "انتخاب بردها",
                "برای چاپ ابتدا از دکمه «انتخاب بردها» یک یا چند برد را انتخاب کنید.",
            )
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        try:
            configure_printer(printer, self.sheet_layout)
        except Exception as exc:  # noqa: BLE001 - handle unsupported custom media before showing the dialog
            QMessageBox.warning(
                self, "تنظیم پرینتر", f"این پرینتر اندازه صفحه را نپذیرفت: {type(exc).__name__}: {exc}"
            )
            return
        dialog = QPrintDialog(printer, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            profile = self.printer_profiles.load(printer.printerName().strip())
            count = print_sheet(
                printer,
                self.template,
                records,
                self.sheet_layout,
                calibration=profile,
            )
        except Exception as exc:  # noqa: BLE001 - report printer and rendering errors
            QMessageBox.critical(
                self, "چاپ", f"چاپ انجام نشد: {type(exc).__name__}: {exc}"
            )
            return
        self.status.setText(
            f"{count} لیبل برای چاپ به صف پرینتر ارسال شد."
        )
