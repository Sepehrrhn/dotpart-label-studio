from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from dotpart import __version__
from dotpart.setup.prerequisites import (
    CheckStatus,
    apple_mobile_device_service_state,
    check_prerequisites,
)
from dotpart.ui.setup_wizard import SetupWizard


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"Dotpart Label Studio — {__version__}")
        self.resize(1100, 720)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        container = QWidget()
        layout = QVBoxLayout(container)
        heading = QLabel("DOTPART LABEL STUDIO")
        heading.setStyleSheet("font-size: 24px; font-weight: 700; color: #15243b;")
        subtitle = QLabel("مدیریت اطلاعات برد، طراحی قالب و چاپ لیبل")
        subtitle.setStyleSheet("font-size: 15px; color: #596579;")
        setup_button = QPushButton("بررسی پیش‌نیازها و ارتباط با برد")
        setup_button.clicked.connect(self.open_setup)
        layout.addWidget(heading)
        layout.addWidget(subtitle)
        layout.addStretch(1)
        layout.addWidget(setup_button)
        layout.addStretch(2)
        container.setStyleSheet("background: #f7f8fa; padding: 24px;")
        self.setCentralWidget(container)
        QTimer.singleShot(250, self.open_setup_if_needed)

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
