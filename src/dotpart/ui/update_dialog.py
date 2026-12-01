from __future__ import annotations

from http.client import HTTPException
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dotpart import __version__
from dotpart.update_service import (
    UpdateError,
    UpdateInfo,
    app_data_directory,
    check_for_update,
    download_verified_installer,
    launch_update_installer,
)


class UpdateCheckWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

    def run(self) -> None:
        try:
            self.completed.emit(check_for_update(__version__))
        except (UpdateError, OSError, ValueError, HTTPException) as exc:
            self.failed.emit(str(exc))


class _DownloadWorker(QThread):
    progress_changed = Signal(int, int)
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, update: UpdateInfo, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.update = update

    def run(self) -> None:
        try:
            destination = app_data_directory() / "updates" / self.update.version
            installer = download_verified_installer(
                self.update,
                destination,
                self.progress_changed.emit,
            )
            self.completed.emit(str(installer))
        except (UpdateError, OSError, ValueError, HTTPException) as exc:
            self.failed.emit(str(exc))


class UpdateDialog(QDialog):
    """Checks the public stable feed and performs a verified one-click Windows update."""

    def __init__(
        self,
        parent: QWidget | None = None,
        known_update: UpdateInfo | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("به‌روزرسانی Dotpart Label Studio")
        self.setMinimumWidth(540)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._update = known_update
        self._worker: QThread | None = None
        self._pending_auto_install = False
        self._build_ui()
        if self._update is not None:
            self._show_update(self._update)
            QTimer.singleShot(0, self.install_update)
        else:
            self.check_for_updates()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)

        heading = QLabel("به‌روزرسانی برنامه")
        heading.setStyleSheet("font-size: 17pt; font-weight: 800; color: #173454;")
        root.addWidget(heading)

        self.status = QLabel("در حال بررسی نسخه‌های جدید...")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-size: 10pt; color: #35445a;")
        root.addWidget(self.status)

        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details.setStyleSheet(
            "background: #f3f6fa; border: 1px solid #e1e7ef; "
            "border-radius: 8px; padding: 12px; color: #29394e;"
        )
        self.details.hide()
        root.addWidget(self.details)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        root.addWidget(self.progress)

        buttons = QHBoxLayout()
        self.check_button = QPushButton("بررسی مجدد")
        self.check_button.clicked.connect(self.check_for_updates)
        buttons.addWidget(self.check_button)

        self.install_button = QPushButton("دانلود و نصب به‌روزرسانی")
        self.install_button.setEnabled(False)
        self.install_button.clicked.connect(self.install_update)
        buttons.addWidget(self.install_button)

        self.close_button = QPushButton("بستن")
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.close_button)
        root.addLayout(buttons)

        self.setStyleSheet("""
            QDialog { background: #ffffff; color: #172033; }
            QPushButton {
                padding: 9px 13px; border: 1px solid #cbd5e1;
                border-radius: 8px; background: #f8fafc; font-weight: 600;
            }
            QPushButton:hover { background: #eaf0f6; }
            QPushButton:disabled { color: #98a2b3; }
            QProgressBar {
                height: 13px; border: 1px solid #d5dde7;
                border-radius: 6px; background: #f2f5f8; text-align: center;
            }
            QProgressBar::chunk { background: #28547d; border-radius: 5px; }
        """)

    def check_for_updates(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._update = None
        self.details.hide()
        self.install_button.setEnabled(False)
        self.check_button.setEnabled(False)
        self.close_button.setEnabled(False)
        self.progress.hide()
        self.status.setText("در حال اتصال امن به سرور به‌روزرسانی...")
        worker = UpdateCheckWorker(self)
        worker.completed.connect(self._check_completed)
        worker.failed.connect(self._operation_failed)
        worker.finished.connect(self._worker_finished)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _check_completed(self, update: UpdateInfo | None) -> None:
        if update is None:
            self._update = None
            self.status.setText(f"برنامه به‌روز است. نسخه نصب‌شده: {__version__}")
            self.details.hide()
            self.install_button.setEnabled(False)
            return
        self._show_update(update)
        self._pending_auto_install = True

    def _show_update(self, update: UpdateInfo) -> None:
        self._update = update
        self.status.setText(
            f"نسخه جدید {update.version} برای نصب آماده است "
            f"(نسخه فعلی: {update.current_version})."
        )
        note = update.release_notes.strip() or "توضیحات جداگانه‌ای برای این نسخه ثبت نشده است."
        published = f"\nتاریخ انتشار: {update.published_at}" if update.published_at else ""
        size_mb = update.installer_size / (1024 * 1024)
        self.details.setText(
            f"تغییرات نسخه:\n{note}{published}\n"
            f"\nحجم دانلود: {size_mb:.1f} مگابایت"
            "\n\nاطلاعات موجودی، قالب‌های لیبل و تنظیمات محلی حفظ می‌شوند."
        )
        self.details.show()
        self.install_button.setEnabled(True)

    def install_update(self) -> None:
        if self._update is None:
            return
        if self._worker is not None and self._worker.isRunning():
            return
        update = self._update
        self.check_button.setEnabled(False)
        self.install_button.setEnabled(False)
        self.close_button.setEnabled(False)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.show()
        self.status.setText("در حال دانلود و بررسی سلامت فایل نصب‌کننده...")
        worker = _DownloadWorker(update, self)
        worker.progress_changed.connect(self._download_progress)
        worker.completed.connect(self._download_completed)
        worker.failed.connect(self._operation_failed)
        worker.finished.connect(self._worker_finished)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _download_progress(self, received: int, total: int) -> None:
        if total <= 0:
            self.progress.setRange(0, 0)
            return
        if self.progress.maximum() == 0:
            self.progress.setRange(0, 100)
        self.progress.setValue(min(100, int(received * 100 / total)))
        self.status.setText(
            f"دانلود و بررسی فایل: {received / (1024 * 1024):.1f} از "
            f"{total / (1024 * 1024):.1f} مگابایت"
        )

    def _download_completed(self, installer_path: str) -> None:
        try:
            launch_update_installer(Path(installer_path))
        except (OSError, UpdateError) as exc:
            self._operation_failed(str(exc))
            return

        self.status.setText(
            "فایل به‌روزرسانی تأیید شد. برنامه بسته می‌شود و نصب‌کننده، "
            "نسخه جدید را نصب و دوباره اجرا می‌کند."
        )
        self.install_button.setEnabled(False)
        application = QApplication.instance()
        if application is not None:
            QTimer.singleShot(450, application.quit)

    def _operation_failed(self, message: str) -> None:
        self.status.setText(f"عملیات به‌روزرسانی انجام نشد:\n{message}")
        self.check_button.setEnabled(True)
        self.install_button.setEnabled(self._update is not None)
        self.progress.hide()
        QMessageBox.warning(self, "به‌روزرسانی ناموفق", message)

    def _worker_finished(self) -> None:
        self.check_button.setEnabled(True)
        self.close_button.setEnabled(True)
        self._worker = None
        if self._pending_auto_install and self._update is not None:
            self._pending_auto_install = False
            QTimer.singleShot(0, self.install_update)

    def closeEvent(self, event) -> None:
        if self._worker is not None and self._worker.isRunning():
            event.ignore()
            return
        event.accept()
