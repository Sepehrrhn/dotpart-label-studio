from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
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


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"Dotpart Label Studio — {__version__}")
        self.resize(1380, 820)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        container = QWidget()
        layout = QVBoxLayout(container)
        heading = QLabel("DOTPART LABEL STUDIO")
        heading.setStyleSheet("font-size: 24px; font-weight: 700; color: #15243b;")
        subtitle = QLabel("شناسایی برد آیفون، مدیریت موجودی و چاپ لیبل")
        subtitle.setStyleSheet("font-size: 15px; color: #596579;")

        setup_button = QPushButton("بررسی پیش‌نیازها و تنظیمات USB")
        setup_button.setMinimumHeight(36)
        setup_button.clicked.connect(self.open_setup)

        self.tabs = QTabWidget()
        self.device_panel = DevicePanel()
        self.inventory_panel = InventoryPanel()
        self.designer_panel = LabelDesignerPanel()
        self.device_panel.board_saved.connect(self._board_saved)
        self.tabs.addTab(self.device_panel, "شناسایی برد")
        self.tabs.addTab(self.inventory_panel, "موجودی بردها")
        self.tabs.addTab(self.designer_panel, "طراحی لیبل")

        layout.addWidget(heading)
        layout.addWidget(subtitle)
        layout.addWidget(setup_button)
        layout.addWidget(self.tabs, 1)
        container.setStyleSheet("background: #f7f8fa; padding: 24px;")
        self.setCentralWidget(container)
        QTimer.singleShot(250, self.open_setup_if_needed)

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


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Dotpart Label Studio")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
