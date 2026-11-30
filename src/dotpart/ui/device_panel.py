from __future__ import annotations

import asyncio

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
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
from dotpart.device.presentation import (
    card_columns_for_width,
    field_columns_for_width,
    format_reported_capacity,
)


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
    """Responsive hardware identification cards with explicit save-to-inventory action."""

    board_saved = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker: _DetectionWorker | None = None
        self._presence_worker: _PresenceWorker | None = None
        self._last_presence: set[tuple[str, ...]] | None = None
        self._pending_auto_scan = False
        self._devices: list[DetectedDevice] = []
        self._cards: list[QFrame] = []
        self._card_select_buttons: list[QPushButton] = []
        self._card_field_grids: list[tuple[QGridLayout, list[QFrame]]] = []
        self._selected_device_index: int | None = None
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
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(9)

        header = QHBoxLayout()
        heading_group = QVBoxLayout()
        title = QLabel("شناسایی برد متصل")
        title.setObjectName("panelTitle")
        subtitle = QLabel("نمایش همهٔ مشخصات در کارت‌های خوانا؛ بدون اسکرول افقی")
        subtitle.setObjectName("panelSubtitle")
        heading_group.addWidget(title)
        heading_group.addWidget(subtitle)
        header.addLayout(heading_group, 1)

        self.detect_button = QPushButton("اسکن USB و شناسایی")
        self.detect_button.setObjectName("primaryButton")
        self.detect_button.setMinimumHeight(42)
        self.detect_button.clicked.connect(self.detect_devices)
        header.addWidget(self.detect_button)

        self.request_pair_button = QPushButton("درخواست Trust")
        self.request_pair_button.setObjectName("secondaryButton")
        self.request_pair_button.setMinimumHeight(42)
        self.request_pair_button.setToolTip(
            "فقط با تأیید شما، پیام Trust روی آیفون درخواست می‌شود."
        )
        self.request_pair_button.clicked.connect(self.request_pairing)
        header.addWidget(self.request_pair_button)
        root.addLayout(header)

        status_frame = QFrame()
        status_frame.setObjectName("statusCard")
        status_layout = QVBoxLayout(status_frame)
        status_layout.setContentsMargins(14, 10, 14, 10)
        status_layout.setSpacing(6)
        self.status_label = QLabel(
            "پایش خودکار USB فعال است. با اتصال یا جداسازی برد در Normal، Recovery یا DFU، "
            "اطلاعات به‌صورت خودکار تازه می‌شود."
        )
        self.status_label.setWordWrap(True)
        self.status_label.setObjectName("statusText")
        status_layout.addWidget(self.status_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setMaximumHeight(5)
        self.progress.hide()
        status_layout.addWidget(self.progress)
        root.addWidget(status_frame)

        section_header = QHBoxLayout()
        section_title = QLabel("مشخصات دستگاه")
        section_title.setObjectName("sectionTitle")
        self.device_count_label = QLabel("هنوز دستگاهی شناسایی نشده است")
        self.device_count_label.setObjectName("mutedLabel")
        section_header.addWidget(section_title)
        section_header.addStretch(1)
        section_header.addWidget(self.device_count_label)
        root.addLayout(section_header)

        self.cards_scroll = QScrollArea()
        self.cards_scroll.setObjectName("deviceScrollArea")
        self.cards_scroll.setWidgetResizable(True)
        self.cards_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.cards_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.cards_host = QWidget()
        self.cards_host.setObjectName("cardsHost")
        self.cards_grid = QGridLayout(self.cards_host)
        self.cards_grid.setContentsMargins(2, 2, 8, 2)
        self.cards_grid.setHorizontalSpacing(12)
        self.cards_grid.setVerticalSpacing(12)
        self.cards_scroll.setWidget(self.cards_host)
        self.cards_scroll.setMinimumHeight(150)
        root.addWidget(self.cards_scroll, 1)

        self.empty_state = QLabel(
            "برای شروع، برد آیفون را با کابل USB متصل کنید.\n"
            "پس از شناسایی، مشخصات در همین بخش نمایش داده می‌شوند."
        )
        self.empty_state.setObjectName("emptyState")
        self.empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cards_grid.addWidget(self.empty_state, 0, 0)
        self._empty_state_visible = True

        footer = QHBoxLayout()
        self.save_button = QPushButton("ثبت دستگاه انتخاب‌شده در موجودی")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setEnabled(False)
        self.save_button.setMinimumHeight(40)
        self.save_button.clicked.connect(self.save_selected_device)
        footer.addWidget(self.save_button)
        footer.addStretch(1)
        root.addLayout(footer)

        self.details = QPlainTextEdit()
        self.details.setObjectName("diagnosticDetails")
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(58)
        self.details.setPlaceholderText(
            "گزارش تشخیصی و علت فیلدهای غیرقابل‌دسترسی پس از اسکن اینجا نمایش داده می‌شود."
        )
        root.addWidget(self.details)

        self.setStyleSheet("""
            QWidget { color: #172033; }
            QLabel#panelTitle { font-size: 19px; font-weight: 700; color: #14243d; }
            QLabel#panelSubtitle { color: #718096; font-size: 10pt; }
            QLabel#sectionTitle { font-size: 13pt; font-weight: 700; color: #243650; }
            QLabel#mutedLabel { color: #718096; }
            QFrame#statusCard {
                background: #edf4fb; border: 1px solid #d8e5f3; border-radius: 11px;
            }
            QLabel#statusText { color: #304761; }
            QScrollArea#deviceScrollArea {
                background: transparent; border: 0;
            }
            QWidget#cardsHost { background: transparent; }
            QLabel#emptyState {
                color: #74839a; background: #ffffff; border: 1px dashed #cbd5e1;
                border-radius: 12px; padding: 28px; min-height: 110px;
            }
            QFrame#deviceCard {
                background: #ffffff; border: 1px solid #dce4ee; border-radius: 13px;
            }
            QFrame#deviceCard[selected="true"] {
                border: 2px solid #2b6cb0;
                background: #fbfdff;
            }
            QLabel#deviceName { font-size: 14px; font-weight: 700; color: #1b2f4b; }
            QLabel#deviceSubtitle { color: #718096; font-size: 9pt; }
            QFrame#fieldTile {
                background: #f5f8fc; border: 1px solid #e8edf4; border-radius: 8px;
            }
            QLabel#fieldName { color: #718096; font-size: 9pt; }
            QLabel#fieldValue { color: #1f2f45; font-weight: 600; font-size: 10pt; }
            QPushButton {
                padding: 8px 13px; border: 0; border-radius: 8px;
                background: #e8eef7; color: #1e3a5f; font-weight: 600;
            }
            QPushButton:hover { background: #dce7f5; }
            QPushButton:disabled { background: #e2e8f0; color: #94a3b8; }
            QPushButton#primaryButton { background: #18365b; color: white; }
            QPushButton#primaryButton:hover { background: #244b78; }
            QPushButton#secondaryButton {
                background: #e6eef8; color: #1c3e66; border: 1px solid #d3dfed;
            }
            QPushButton#secondaryButton:hover { background: #d8e6f5; }
            QPushButton#deviceSelectButton[selected="true"] {
                background: #e6f5ed; color: #17613d; border: 1px solid #b9e2ca;
            }
            QPlainTextEdit#diagnosticDetails {
                background: #ffffff; border: 1px solid #e0e7ef; border-radius: 9px;
                color: #526174; padding: 6px;
            }
            QProgressBar {
                background: #dce6f1; border: 0; border-radius: 2px;
            }
            QProgressBar::chunk { background: #2b6cb0; border-radius: 2px; }
        """)

    def resizeEvent(self, event: object) -> None:
        super().resizeEvent(event)
        QTimer.singleShot(0, self._layout_device_cards)

    def _layout_device_cards(self) -> None:
        while self.cards_grid.count():
            self.cards_grid.takeAt(0)
        if self._empty_state_visible:
            self.cards_grid.addWidget(self.empty_state, 0, 0)
            return
        viewport_width = self.cards_scroll.viewport().width()
        columns = (
            1
            if len(self._cards) == 1
            else card_columns_for_width(viewport_width)
        )
        for index, card in enumerate(self._cards):
            self.cards_grid.addWidget(card, index // columns, index % columns)

        card_width = max(1, viewport_width // columns)
        field_columns = field_columns_for_width(card_width)
        for field_grid, tiles in self._card_field_grids:
            while field_grid.count():
                field_grid.takeAt(0)
            for field_index, tile in enumerate(tiles):
                field_grid.addWidget(
                    tile,
                    field_index // field_columns,
                    field_index % field_columns,
                )

    def _field_tile(self, title: str, value: str) -> QFrame:
        tile = QFrame()
        tile.setObjectName("fieldTile")
        tile.setMinimumHeight(54)
        tile.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(3)
        name_label = QLabel(title)
        name_label.setObjectName("fieldName")
        value_label = QLabel(value)
        value_label.setObjectName("fieldValue")
        value_label.setWordWrap(True)
        value_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(name_label)
        layout.addWidget(value_label)
        return tile

    def _create_device_card(self, device: DetectedDevice, index: int) -> QFrame:
        card = QFrame()
        card.setObjectName("deviceCard")
        card.setProperty("selected", False)
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        root = QVBoxLayout(card)
        root.setContentsMargins(11, 10, 11, 10)
        root.setSpacing(10)

        heading = QVBoxLayout()
        device_name = QLabel(
            device.device_name or device.hardware_model or "دستگاه اپل شناسایی‌شده"
        )
        device_name.setObjectName("deviceName")
        device_name.setWordWrap(True)
        product_type = device.product_type or "ProductType در دسترس نیست"
        mode = device.connection_mode or "حالت اتصال نامشخص"
        device_subtitle = QLabel(f"{product_type}  •  {mode}")
        device_subtitle.setObjectName("deviceSubtitle")
        device_subtitle.setWordWrap(True)
        heading.addWidget(device_name)
        heading.addWidget(device_subtitle)
        root.addLayout(heading)

        values = (
            ("حالت اتصال", _display(device.connection_mode)),
            ("وضعیت فعال‌سازی", _display(device.activation_state)),
            ("نام دستگاه", _display(device.device_name or device.hardware_model)),
            ("ProductType", _display(device.product_type)),
            ("مدل Axxxx", _display(device.model_number)),
            ("Part Number", _display(device.part_number)),
            ("ریجن", _display(device.region_code)),
            ("ظرفیت گزارش‌شده", format_reported_capacity(device.total_disk_capacity_bytes)),
            ("IMEI", _display(device.imei)),
            ("Serial Number", _display(device.serial_number)),
            ("ECID", _display(device.ecid)),
        )
        fields = QGridLayout()
        fields.setHorizontalSpacing(8)
        fields.setVerticalSpacing(7)
        field_tiles = [
            self._field_tile(name, value)
            for name, value in values
        ]
        for field_index, tile in enumerate(field_tiles):
            fields.addWidget(tile, field_index // 2, field_index % 2)
        self._card_field_grids.append((fields, field_tiles))
        root.addLayout(fields)

        select_button = QPushButton("انتخاب برای ثبت در موجودی")
        select_button.setObjectName("deviceSelectButton")
        select_button.clicked.connect(
            lambda _checked=False, device_index=index: self._select_device(device_index)
        )
        root.addWidget(select_button)
        self._card_select_buttons.append(select_button)
        return card

    def _select_device(self, index: int) -> None:
        if index < 0 or index >= len(self._cards):
            return
        self._selected_device_index = index
        for card_index, card in enumerate(self._cards):
            selected = card_index == index
            card.setProperty("selected", selected)
            card.style().unpolish(card)
            card.style().polish(card)
            button = self._card_select_buttons[card_index]
            button.setProperty("selected", selected)
            button.setText("انتخاب شده ✓" if selected else "انتخاب برای ثبت در موجودی")
            button.style().unpolish(button)
            button.style().polish(button)
        self.save_button.setEnabled(True)

    def _clear_device_cards(self) -> None:
        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            widget = item.widget()
            if widget is not None and widget is not self.empty_state:
                widget.deleteLater()
        self._cards.clear()
        self._card_select_buttons.clear()
        self._card_field_grids.clear()
        self._selected_device_index = None
        self._empty_state_visible = True
        self.cards_grid.addWidget(self.empty_state, 0, 0)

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
                "درخواست Trust ارسال می‌شود؛ قفل آیفون را باز نگه دارید و پیام اعتماد را روی گوشی تأیید کنید..."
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
        self._clear_device_cards()
        self._devices = []

        if isinstance(result, Exception):
            self.status_label.setText("اسکن دستگاه کامل نشد.")
            self.device_count_label.setText("خطا در شناسایی")
            self.details.setPlainText(f"خطای فنی: {type(result).__name__}: {result}")
            self.save_button.setEnabled(False)
            return

        if not isinstance(result, DetectionResult):
            self.status_label.setText("پاسخ موتور تشخیص قابل شناسایی نبود.")
            self.device_count_label.setText("پاسخ نامعتبر")
            self.details.setPlainText("نوع داده برگشتی با ساختار مورد انتظار سازگار نیست.")
            self.save_button.setEnabled(False)
            return

        self.status_label.setText(result.message)
        for device in result.devices:
            self._devices.append(device)
            self._cards.append(
                self._create_device_card(device, len(self._cards))
            )

        self._empty_state_visible = not bool(self._cards)
        if self._empty_state_visible:
            self.cards_grid.addWidget(self.empty_state, 0, 0)
            self.device_count_label.setText("دستگاهی شناسایی نشد")
        else:
            self.device_count_label.setText(
                f"{len(self._devices)} دستگاه شناسایی شد"
            )
            self._layout_device_cards()
            self._select_device(0)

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
                "اطلاعاتی که در دسترس نبودند حدس زده نشده‌اند. بردی که در Activation Lock یا Setup Assistant مانده باشد "
                "ممکن است حتی درخواست Trust را هم نتواند تأیید کند."
            )
        self.details.setPlainText("\n".join(warnings) if warnings else "هشداری گزارش نشد.")

    def save_selected_device(self) -> None:
        index = self._selected_device_index
        if index is None or index < 0 or index >= len(self._devices):
            QMessageBox.information(
                self, "انتخاب دستگاه", "ابتدا کارت دستگاه موردنظر را انتخاب کنید."
            )
            return

        device = self._devices[index]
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
