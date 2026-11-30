from __future__ import annotations

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dotpart.setup.installer import InstallOutcome, PrerequisiteInstaller
from dotpart.setup.prerequisites import CheckStatus, check_prerequisites


class _InstallWorker(QThread):
    finished_result = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.installer = PrerequisiteInstaller()

    def run(self) -> None:
        self.finished_result.emit(self.installer.install_apple_mobile_device_support())


class SetupWizard(QDialog):
    """First-run setup wizard. Bundled Python packages need no separate install."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("راه‌اندازی دات‌پارت لیبل استودیو")
        self.setMinimumSize(720, 560)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._worker: _InstallWorker | None = None
        self._auto_install_attempted = False
        self._build_ui()
        self.refresh_checks()
        # Start prerequisite setup automatically when Apple USB support is missing.
        QTimer.singleShot(700, self._auto_install_missing_prerequisite)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        title = QLabel("راه‌اندازی اولیه Dotpart Label Studio")
        title.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        root.addWidget(title)

        intro = QLabel(
            "برنامه مستقل است و Python یا کتابخانه‌های آن را جداگانه نصب نمی‌کنید. "
            "اگر سرویس USB اپل آماده نباشد، آماده‌سازی آن به‌صورت خودکار آغاز می‌شود. "
            "در صورت نیاز فقط تأیید استاندارد UAC ویندوز لازم است."
        )
        intro.setWordWrap(True)
        root.addWidget(intro)

        self.check_list = QListWidget()
        self.check_list.setSpacing(7)
        root.addWidget(self.check_list, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        root.addWidget(self.progress)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(105)
        self.log.setPlaceholderText("گزارش عملیات نصب و بررسی در این قسمت نمایش داده می‌شود.")
        root.addWidget(self.log)

        buttons = QHBoxLayout()
        self.refresh_button = QPushButton("بررسی مجدد")
        self.refresh_button.clicked.connect(self.refresh_checks)
        buttons.addWidget(self.refresh_button)

        self.install_button = QPushButton("نصب خودکار پیش‌نیاز ارتباط USB اپل")
        self.install_button.clicked.connect(self.install_apple_support)
        buttons.addWidget(self.install_button)

        self.close_button = QPushButton("بستن")
        self.close_button.clicked.connect(self.accept)
        buttons.addWidget(self.close_button)
        root.addLayout(buttons)

        self.setStyleSheet("""
            QDialog { background: #f7f8fa; color: #172033; }
            QListWidget { background: white; border: 1px solid #dce1e8; border-radius: 9px; padding: 8px; }
            QListWidget::item { padding: 8px; border-bottom: 1px solid #eef0f3; }
            QPushButton { padding: 9px 14px; border: 1px solid #cbd2dc; border-radius: 7px; background: white; }
            QPushButton:hover { background: #edf2f8; }
            QPushButton:disabled { color: #858b95; }
            QPlainTextEdit { background: white; border: 1px solid #dce1e8; border-radius: 8px; }
        """)

    def refresh_checks(self) -> None:
        checks = check_prerequisites()
        self.check_list.clear()
        for check in checks:
            marker = {
                CheckStatus.READY: "●",
                CheckStatus.MISSING: "○",
                CheckStatus.WARNING: "▲",
                CheckStatus.INFO: "ℹ",
            }[check.status]
            item = QListWidgetItem(f"{marker}  {check.title}\n    {check.detail}")
            item.setData(Qt.ItemDataRole.UserRole, check.key)
            if check.status == CheckStatus.READY:
                item.setForeground(Qt.GlobalColor.darkGreen)
            elif check.status == CheckStatus.MISSING:
                item.setForeground(Qt.GlobalColor.red)
            else:
                item.setForeground(Qt.GlobalColor.darkYellow)
            self.check_list.addItem(item)
        service_check = next(
            (check for check in checks if check.key == "apple_mobile_device_service"),
            None,
        )
        self.install_button.setEnabled(bool(service_check and service_check.can_auto_install))
        self.log.appendPlainText("بررسی پیش‌نیازها انجام شد.")

    def _auto_install_missing_prerequisite(self) -> None:
        if self._auto_install_attempted:
            return
        self._auto_install_attempted = True
        checks = check_prerequisites()
        service_check = next(
            (check for check in checks if check.key == "apple_mobile_device_service"),
            None,
        )
        if service_check and service_check.can_auto_install:
            self.log.appendPlainText(
                "پیش‌نیاز USB اپل آماده نیست؛ نصب/فعال‌سازی خودکار آغاز می‌شود."
            )
            self._start_apple_support_install()

    def install_apple_support(self) -> None:
        answer = QMessageBox.question(
            self,
            "نصب مؤلفه رسمی اپل",
            "برای ارتباط USB با آیفون، مؤلفه Apple Mobile Device Support لازم است. "
            "برنامه آن را از منبع معتبر دریافت می‌کند، امضای دیجیتال ناشر را بررسی می‌کند "
            "و نصب را انجام می‌دهد. ممکن است ویندوز پنجره تأیید دسترسی مدیر (UAC) نشان دهد.\n\n"
            "آیا نصب این مؤلفه را آغاز کنیم؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._start_apple_support_install()

    def _start_apple_support_install(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.install_button.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.close_button.setEnabled(False)
        self.progress.show()
        self.log.appendPlainText("در حال آماده‌سازی سرویس USB اپل...")
        self._worker = _InstallWorker()
        self._worker.finished_result.connect(self._install_finished)
        self._worker.start()

    def _install_finished(self, outcome: InstallOutcome) -> None:
        self.progress.hide()
        self.refresh_button.setEnabled(True)
        self.close_button.setEnabled(True)
        self.log.appendPlainText(outcome.message)
        if outcome.success:
            QMessageBox.information(self, "نصب انجام شد", outcome.message)
        else:
            QMessageBox.warning(self, "نصب کامل نشد", outcome.message)
        self.refresh_checks()

    def closeEvent(self, event) -> None:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(self, "عملیات در حال اجراست", "لطفاً تا پایان عملیات نصب صبر کنید.")
            event.ignore()
            return
        event.accept()
