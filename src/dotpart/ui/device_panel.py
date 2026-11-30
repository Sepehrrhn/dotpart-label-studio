from __future__ import annotations

import asyncio

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dotpart.core.models import DetectedDevice
from dotpart.database import BoardRepository
from dotpart.device.detection import (
    DetectionResult,
    detect_all_devices,
    probe_device_presence,
)
from dotpart.device.monitor import presence_delta
from dotpart.device.presentation import format_reported_capacity


def _display(value: str | int | None) -> str:
    if value is None or value == "":
        return "در دسترس نیست"
    return str(value)


class _DetectionWorker(QThread):
    completed = Signal(object)

    def __init__(self, parent: QWidget | None = None, *, request_pairing: bool = False) -> None:
        super().__init__(parent)
        self.request_pairing = request_pairing

    def run(self) -> None:
        try:
            self.completed.emit(
                asyncio.run(
                    detect_all_devices(
                        timeout_seconds=12.0,
                        request_pairing=self.request_pairing,
                    )
                )
            )
        except Exception as exc:  # noqa: BLE001 - prevent third-party USB errors from crashing the GUI
            self.completed.emit(exc)


class _PresenceWorker(QThread):
    completed = Signal(object)

    def run(self) -> None:
        try:
            self.completed.emit(
                asyncio.run(probe_device_presence(timeout_seconds=2.5))
            )
        except Exception as exc:  # noqa: BLE001 - USB presence monitoring is best-effort
            self.completed.emit(exc)


class DevicePanel(QWidget):
    """Read-only hardware identification view with explicit save-to-inventory action."""

    board_saved = Signal(object)

    columns = (
        "حالت اتصال",
        "وضعیت فعال‌سازی",
        "نام دستگاه",
        "ProductType",
        "مدل Axxxx",
        "Part Number",
        "ریجن",
        "ظرفیت گزارش‌شده",
        "IMEI",
        "Serial",
        "ECID",
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker: _DetectionWorker | None = None
        self._presence_worker: _PresenceWorker | None = None
        self._last_presence: set[tuple[str, ...]] | None = None
        self._pending_auto_scan = False
        self._devices: list[DetectedDevice] = []
        self._repository = BoardRepository()
        self._build_ui()

        # Presence probing only reads usbmux/libusb connection signatures.
        # It never opens Lockdown or attempts pairing.
        self._presence_timer = QTimer(self)
        self._presence_timer.setInterval(2500)
        self._presence_timer.timeout.connect(self._poll_device_presence)
        self._presence_timer.start()
        QTimer.singleShot(500, self._poll_device_presence)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        header = QHBoxLayout()
        title = QLabel("شناسایی برد متصل")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #17243b;")
        header.addWidget(title)
        header.addStretch(1)

        self.detect_button = QPushButton("اسکن USB و شناسایی برد")
        self.detect_button.setMinimumHeight(38)
        self.detect_button.clicked.connect(self.detect_devices)
        header.addWidget(self.detect_button)

        self.request_pair_button = QPushButton("درخواست Trust برای اطلاعات کامل")
        self.request_pair_button.setMinimumHeight(38)
        self.request_pair_button.clicked.connect(self.request_pairing)
        header.addWidget(self.request_pair_button)
        root.addLayout(header)

        self.status_label = QLabel(
            "پایش خودکار USB فعال است؛ با اتصال یا جداسازی برد در Normal، Recovery یا DFU، وضعیت شناسایی تازه می‌شود. "
            "برای اسکن فوری می‌توانید از دکمه بالا استفاده کنید."
        )
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color: #586477; padding: 4px 0;")
        root.addWidget(self.status_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        root.addWidget(self.progress)

        group = QGroupBox("اطلاعات قابل دسترسی از دستگاه")
        group_layout = QVBoxLayout(group)
        self.table = QTableWidget(0, len(self.columns))
        self.table.setHorizontalHeaderLabels(self.columns)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setMinimumHeight(190)
        self.table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        group_layout.addWidget(self.table)

        save_row = QHBoxLayout()
        self.save_button = QPushButton("ثبت برد انتخاب‌شده در موجودی")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self.save_selected_device)
        save_row.addWidget(self.save_button)
        save_row.addStretch(1)
        group_layout.addLayout(save_row)
        root.addWidget(group, 1)

        warning_title = QLabel("گزارش و محدودیت‌های دسترسی")
        warning_title.setStyleSheet("font-weight: 600;")
        root.addWidget(warning_title)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(120)
        self.details.setPlaceholderText(
            "هشدارهای ارتباط USB و فیلدهای غیرقابل‌دسترسی اینجا نمایش داده می‌شوند."
        )
        root.addWidget(self.details)

        self.setStyleSheet("""
            QWidget { color: #172033; }
            QGroupBox { font-weight: 600; border: 1px solid #dce1e8; border-radius: 9px; margin-top: 8px; padding-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; right: 12px; padding: 0 5px; }
            QTableWidget { background: white; border: 1px solid #dce1e8; gridline-color: #e7ebf0; }
            QHeaderView::section { background: #edf1f6; padding: 7px; border: 0; font-weight: 600; }
            QPushButton { padding: 8px 14px; border: 0; border-radius: 7px; background: #172b4d; color: white; }
            QPushButton:hover { background: #263f66; }
            QPushButton:disabled { background: #9aa5b5; }
            QPlainTextEdit { background: white; border: 1px solid #dce1e8; border-radius: 8px; }
        """)

    def _poll_device_presence(self) -> None:
        if self._presence_worker is not None and self._presence_worker.isRunning():
            return
        worker = _PresenceWorker(self)
        self._presence_worker = worker
        worker.completed.connect(self._on_device_presence)
        worker.finished.connect(
            lambda current=worker: self._presence_worker_finished(current)
        )
        worker.start()

    def _presence_worker_finished(self, worker: _PresenceWorker) -> None:
        if self._presence_worker is worker:
            self._presence_worker = None
        worker.deleteLater()

    def _on_device_presence(self, result: object) -> None:
        if result is None or isinstance(result, Exception):
            self._last_presence = None
            return
        current = {
            tuple(signature)
            for signature in result
            if isinstance(signature, (tuple, list))
        }
        added, removed = presence_delta(current, self._last_presence)
        self._last_presence = current
        if added or removed:
            self._pending_auto_scan = True
            if self._worker is None or not self._worker.isRunning():
                self._start_detection(automatic=True)

    def detect_devices(self) -> None:
        self._start_detection(automatic=False)

    def request_pairing(self) -> None:
        answer = QMessageBox.question(
            self,
            "درخواست اعتماد آیفون",
            "برای خواندن اطلاعات کامل، برنامه باید از آیفون درخواست Trust کند.\n\n"
            "در صورت تأیید روی خود آیفون، یک Pair Record برای همین حساب ویندوز ذخیره می‌شود "
            "و اسکن اطلاعات دوباره انجام خواهد شد.\n\n"
            "این کار فقط مجوز ارتباط این رایانه با گوشی را ثبت می‌کند؛ برنامه فرمانی برای "
            "تغییر اطلاعات یا تنظیمات دستگاه اجرا نمی‌کند. ادامه می‌دهید؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._start_detection(automatic=False, request_pairing=True)

    def _start_detection(self, *, automatic: bool, request_pairing: bool = False) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._pending_auto_scan = False
        self.detect_button.setEnabled(False)
        self.request_pair_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.progress.show()
        if request_pairing:
            self.status_label.setText(
                "درخواست Trust ارسال می‌شود؛ قفل آیفون را باز نگه دارید و روی گوشی پیام اعتماد را تأیید کنید..."
            )
        elif automatic:
            self.status_label.setText(
                "تغییر وضعیت USB شناسایی شد؛ در حال خواندن اطلاعات قابل‌دسترسی..."
            )
        else:
            self.status_label.setText("در حال بررسی سرویس اپل و اسکن رابط USB...")
        self.details.clear()
        worker = _DetectionWorker(self, request_pairing=request_pairing)
        self._worker = worker
        worker.completed.connect(self._show_result)
        worker.finished.connect(lambda current=worker: self._worker_finished(current))
        worker.start()

    def _worker_finished(self, worker: _DetectionWorker) -> None:
        if self._worker is worker:
            self._worker = None
        worker.deleteLater()
        if self._pending_auto_scan:
            QTimer.singleShot(200, lambda: self._start_detection(automatic=True))

    def _show_result(self, result: object) -> None:
        self.progress.hide()
        self.detect_button.setEnabled(True)
        self.request_pair_button.setEnabled(True)
        self.table.setRowCount(0)
        self._devices = []

        if isinstance(result, Exception):
            self.status_label.setText("اسکن دستگاه کامل نشد.")
            self.details.setPlainText(f"خطای فنی: {type(result).__name__}: {result}")
            return

        if not isinstance(result, DetectionResult):
            self.status_label.setText("پاسخ موتور تشخیص قابل شناسایی نبود.")
            self.details.setPlainText("نوع داده برگشتی با ساختار مورد انتظار سازگار نیست.")
            return

        self.status_label.setText(result.message)
        for device in result.devices:
            self._devices.append(device)
            self._append_device(device)

        self.save_button.setEnabled(bool(self._devices))
        warnings = list(result.warnings)
        for index, device in enumerate(result.devices, start=1):
            warnings.extend(f"دستگاه {index}: {item}" for item in device.warnings)
        if not result.devices:
            warnings.append(
                "اگر برد در Recovery یا DFU است و دیده نمی‌شود، ممکن است درایور USB ویندوز نیازمند بررسی باشد. "
                "درایور را فعلاً دستی تغییر ندهید تا با 3uTools تداخل ایجاد نشود."
            )
        if result.devices:
            warnings.append(
                "اطلاعاتی که در دسترس نبودند حدس زده نشده‌اند. بدون Trust/Pairing فقط بخشی از اطلاعات Lockdown ارائه می‌شود؛ "
                "برای برد Activation Lock یا Setup Assistant ممکن است حتی درخواست Trust نیز قابل تأیید نباشد."
            )
        self.details.setPlainText("\n".join(warnings) if warnings else "هشداری گزارش نشد.")

    def _append_device(self, device: DetectedDevice) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        values = [
            _display(device.connection_mode),
            _display(device.activation_state),
            _display(device.device_name or device.hardware_model),
            _display(device.product_type),
            _display(device.model_number),
            _display(device.part_number),
            _display(device.region_code),
            format_reported_capacity(device.total_disk_capacity_bytes),
            _display(device.imei),
            _display(device.serial_number),
            _display(device.ecid),
        ]
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()

    def save_selected_device(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._devices):
            QMessageBox.information(
                self, "انتخاب برد", "ابتدا یک ردیف از فهرست دستگاه‌های شناسایی‌شده را انتخاب کنید."
            )
            return

        device = self._devices[row]
        description = device.device_name or device.product_type or "برد شناسایی‌شده"
        answer = QMessageBox.question(
            self,
            "ثبت برد در موجودی",
            f"اطلاعات قابل‌دسترسی «{description}» با شناسه داخلی جدید ثبت شود؟\n\n"
            "فیلدهای ناموجود خالی می‌مانند و ظرفیت تجاری از مقدار خام دستگاه حدس زده نمی‌شود.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        duplicate = self._repository.find_duplicate_by_identifiers(
            imei1=device.imei,
            imei2=device.imei2,
            serial_number=device.serial_number,
            ecid=device.ecid,
        )
        if duplicate is not None:
            QMessageBox.information(
                self,
                "برد قبلاً ثبت شده است",
                f"این برد با شناسه {duplicate.code} در موجودی وجود دارد. "
                "برای اصلاح مشخصات، به تب موجودی بردها بروید.",
            )
            return

        try:
            record = self._repository.create_from_device(device)
        except Exception as exc:  # noqa: BLE001 - report local database errors to the operator
            QMessageBox.critical(
                self, "ثبت انجام نشد", f"ذخیره اطلاعات در بانک محلی موفق نبود: {type(exc).__name__}: {exc}"
            )
            return

        QMessageBox.information(
            self,
            "برد ثبت شد",
            f"اطلاعات برد با شناسه {record.code} در موجودی محلی ثبت شد.",
        )
        self.board_saved.emit(record)
