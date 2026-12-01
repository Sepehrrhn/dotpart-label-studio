from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from dotpart import __version__
from dotpart.setup.prerequisites import (
    CheckStatus,
    apple_mobile_device_service_state,
    check_prerequisites,
)
from dotpart.ui.designer_panel import LabelDesignerPanel
from dotpart.ui.device_panel import DevicePanel
from dotpart.ui.inventory_panel import InventoryPanel
from dotpart.ui.setup_wizard import SetupWizard
from dotpart.ui.update_dialog import UpdateCheckWorker, UpdateDialog
from dotpart.update_service import UpdateInfo


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"Dotpart Label Studio — {__version__}")
        self.resize(1180, 700)
        self.setMinimumSize(920, 590)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._known_update: UpdateInfo | None = None
        self._auto_update_worker: UpdateCheckWorker | None = None

        container = QWidget()
        container.setObjectName("appSurface")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        header = QFrame()
        header.setObjectName("appHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 16, 20, 16)
        header_layout.setSpacing(16)

        brand_mark = QLabel("DP")
        brand_mark.setObjectName("brandMark")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark.setFixedSize(54, 54)

        title_group = QVBoxLayout()
        heading = QLabel("Dotpart Label Studio")
        heading.setObjectName("appTitle")
        subtitle = QLabel("شناسایی برد آیفون، مدیریت موجودی و طراحی و چاپ لیبل")
        subtitle.setObjectName("appSubtitle")
        title_group.addWidget(heading)
        title_group.addWidget(subtitle)

        self.update_button = QPushButton("بررسی به‌روزرسانی")
        self.update_button.setObjectName("headerButton")
        self.update_button.setMinimumHeight(40)
        self.update_button.setToolTip("بررسی نسخه جدید و نصب مستقیم از داخل برنامه")
        self.update_button.clicked.connect(self.open_updates)

        self.setup_button = QPushButton("تنظیمات اتصال و پیش‌نیازها")
        self.setup_button.setObjectName("headerButton")
        self.setup_button.setMinimumHeight(40)
        self.setup_button.clicked.connect(self.open_setup)

        header_layout.addWidget(brand_mark)
        header_layout.addLayout(title_group, 1)
        header_layout.addWidget(self.update_button)
        header_layout.addWidget(self.setup_button)
        layout.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(False)
        self.device_panel = DevicePanel()
        self.inventory_panel = InventoryPanel()
        self.designer_panel = LabelDesignerPanel()
        self.device_panel.board_saved.connect(self._board_saved)
        self.tabs.addTab(self.device_panel, "شناسایی برد")
        self.tabs.addTab(self.inventory_panel, "موجودی بردها")
        self.tabs.addTab(self.designer_panel, "طراحی و چاپ لیبل")
        layout.addWidget(self.tabs, 1)

        footer = QLabel(
            f"DOTPART  •  نسخه {__version__}  •  اطلاعات محلی روی همین رایانه نگهداری می‌شود"
        )
        footer.setObjectName("appFooter")
        layout.addWidget(footer, 0, Qt.AlignmentFlag.AlignLeft)

        self.setCentralWidget(container)
        self.setStyleSheet("""
            QMainWindow { background: #f2f5f9; }
            QWidget#appSurface { background: #f2f5f9; }
            QFrame#appHeader {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #142b49, stop:1 #254b73);
                border-radius: 16px;
            }
            QLabel#brandMark {
                background: #ffffff; color: #173454; border-radius: 15px;
                font-size: 17px; font-weight: 800;
            }
            QLabel#appTitle { color: #ffffff; font-size: 20px; font-weight: 800; }
            QLabel#appSubtitle { color: #d6e2ef; font-size: 10pt; }
            QPushButton#headerButton {
                background: #ffffff; color: #193858; border: 0; border-radius: 9px;
                padding: 9px 15px; font-weight: 700;
            }
            QPushButton#headerButton:hover { background: #e9f1f8; }
            QTabWidget#mainTabs::pane {
                background: #ffffff; border: 1px solid #e0e7ef; border-radius: 13px;
                top: -1px;
            }
            QTabBar::tab {
                background: #e8edf4; color: #53647a; padding: 11px 22px;
                margin-left: 5px; border-top-left-radius: 9px; border-top-right-radius: 9px;
                font-weight: 600;
            }
            QTabBar::tab:selected {
                background: #ffffff; color: #183b62; border: 1px solid #e0e7ef;
                border-bottom-color: #ffffff;
            }
            QTabBar::tab:hover:!selected { background: #dce6f1; }
            QLabel#appFooter { color: #8390a2; font-size: 9pt; padding-left: 4px; }
        """)
        QTimer.singleShot(250, self.open_setup_if_needed)
        QTimer.singleShot(3500, self._check_updates_silently)

    def _board_saved(self, _record: object) -> None:
        self.inventory_panel.refresh()
        self.tabs.setCurrentWidget(self.inventory_panel)

    def open_setup_if_needed(self) -> None:
        if apple_mobile_device_service_state() == "not-windows":
            return
        checks = check_prerequisites()
        required_missing = any(check.status == CheckStatus.MISSING for check in checks)
        service_not_running = apple_mobile_device_service_state() != "running"
        if required_missing or service_not_running:
            self.open_setup()

    def open_setup(self) -> None:
        SetupWizard(self).exec()

    def _check_updates_silently(self) -> None:
        if sys.platform != "win32" or self._auto_update_worker is not None:
            return
        worker = UpdateCheckWorker(self)
        worker.completed.connect(self._auto_update_checked)
        worker.failed.connect(self._auto_update_check_failed)
        worker.finished.connect(self._auto_update_worker_finished)
        worker.finished.connect(worker.deleteLater)
        self._auto_update_worker = worker
        worker.start()

    def _auto_update_checked(self, update: UpdateInfo | None) -> None:
        self._known_update = update
        if update is None:
            self.update_button.setText("بررسی به‌روزرسانی")
            self.update_button.setToolTip("برنامه به‌روز است؛ برای بررسی دوباره کلیک کنید.")
            return
        self.update_button.setText(f"نسخه جدید {update.version}")
        self.update_button.setToolTip("نسخه جدید آماده دانلود و نصب است؛ برای ادامه کلیک کنید.")

    def _auto_update_check_failed(self, _message: str) -> None:
        self.update_button.setToolTip(
            "بررسی خودکار انجام نشد؛ برای تلاش مجدد روی این دکمه کلیک کنید."
        )

    def _auto_update_worker_finished(self) -> None:
        self._auto_update_worker = None

    def open_updates(self) -> None:
        UpdateDialog(self, self._known_update).exec()

    def closeEvent(self, event) -> None:
        worker = self._auto_update_worker
        if worker is not None and worker.isRunning():
            event.ignore()
            self.hide()
            worker.finished.connect(self.close)
            return
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Dotpart Label Studio")
    app.setStyle("Fusion")
    font = app.font()
    font.setFamily("Segoe UI")
    font.setPointSize(10)
    app.setFont(font)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
