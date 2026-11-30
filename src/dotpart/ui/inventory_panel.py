from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dotpart.database import BoardRecord, BoardRepository


def _text(value: object | None) -> str:
    return "—" if value is None or value == "" else str(value)


class InventoryPanel(QWidget):
    """Local board inventory browser with search and confirmed-capacity editing."""

    columns = (
        "شناسه دات‌پارت",
        "نام دستگاه",
        "ProductType",
        "مدل",
        "Part Number",
        "ریجن",
        "ظرفیت تأییدشده (GB)",
        "ظرفیت خام (Bytes)",
        "IMEI",
        "Serial",
        "وضعیت",
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repository = BoardRepository()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        header = QHBoxLayout()
        title = QLabel("موجودی بردها")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #17243b;")
        header.addWidget(title)
        header.addStretch(1)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("جستجو بر اساس شناسه، IMEI، مدل، ریجن یا سریال...")
        self.search_box.setMinimumWidth(340)
        self.search_box.textChanged.connect(self.refresh)
        header.addWidget(self.search_box)

        self.refresh_button = QPushButton("به‌روزرسانی")
        self.refresh_button.clicked.connect(self.refresh)
        header.addWidget(self.refresh_button)
        root.addLayout(header)

        self.summary = QLabel("در حال خواندن موجودی محلی...")
        self.summary.setStyleSheet("color: #586477; padding: 4px 0;")
        root.addWidget(self.summary)

        self.table = QTableWidget(0, len(self.columns))
        self.table.setHorizontalHeaderLabels(self.columns)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.capacity_button = QPushButton("ثبت ظرفیت تجاری تأییدشده")
        self.capacity_button.clicked.connect(self.set_confirmed_capacity)
        actions.addWidget(self.capacity_button)

        self.delete_button = QPushButton("حذف رکورد انتخاب‌شده")
        self.delete_button.clicked.connect(self.delete_selected)
        actions.addWidget(self.delete_button)
        actions.addStretch(1)
        root.addLayout(actions)

        self.setStyleSheet("""
            QWidget { color: #172033; }
            QLineEdit { padding: 8px; border: 1px solid #dce1e8; border-radius: 7px; background: white; }
            QTableWidget { background: white; border: 1px solid #dce1e8; gridline-color: #e7ebf0; }
            QHeaderView::section { background: #edf1f6; padding: 7px; border: 0; font-weight: 600; }
            QPushButton { padding: 8px 14px; border: 0; border-radius: 7px; background: #172b4d; color: white; }
            QPushButton:hover { background: #263f66; }
        """)

    def refresh(self, *_args: object) -> None:
        try:
            records = self.repository.list_records(search=self.search_box.text().strip())
        except Exception as exc:  # noqa: BLE001 - surface local database errors to the operator
            self.summary.setText(f"خواندن موجودی ناموفق بود: {type(exc).__name__}")
            return

        self.table.setRowCount(0)
        for record in records:
            self._append_record(record)
        self.summary.setText(
            f"{len(records)} رکورد نمایش داده شد؛ مجموع رکوردهای محلی: {self.repository.count()}"
        )
        self.table.resizeColumnsToContents()

    def _append_record(self, record: BoardRecord) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        values = (
            record.code,
            record.device_name,
            record.product_type,
            record.model_number,
            record.part_number,
            record.region_code,
            record.marketed_capacity_gb,
            record.reported_capacity_bytes,
            record.imei1,
            record.serial_number,
            record.status,
        )
        for column, value in enumerate(values):
            item = QTableWidgetItem(_text(value))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if column == 0:
                item.setData(Qt.ItemDataRole.UserRole, record.id)
            self.table.setItem(row, column, item)

    def _selected_record_id(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return int(value) if value is not None else None

    def set_confirmed_capacity(self) -> None:
        board_id = self._selected_record_id()
        if board_id is None:
            QMessageBox.information(self, "انتخاب برد", "ابتدا یک رکورد را انتخاب کنید.")
            return

        record = self.repository.get(board_id)
        if record is None:
            QMessageBox.warning(self, "رکورد پیدا نشد", "این رکورد دیگر در بانک اطلاعاتی وجود ندارد.")
            self.refresh()
            return

        value, accepted = QInputDialog.getInt(
            self,
            "ظرفیت تجاری تأییدشده",
            "ظرفیت بازاریابی‌شده برد را به گیگابایت وارد کنید:",
            record.marketed_capacity_gb or 128,
            1,
            4096,
            1,
        )
        if not accepted:
            return

        self.repository.update(board_id, marketed_capacity_gb=value)
        self.refresh()

    def delete_selected(self) -> None:
        board_id = self._selected_record_id()
        if board_id is None:
            QMessageBox.information(self, "انتخاب برد", "ابتدا یک رکورد را انتخاب کنید.")
            return

        record = self.repository.get(board_id)
        if record is None:
            self.refresh()
            return
        answer = QMessageBox.question(
            self,
            "حذف رکورد",
            f"رکورد {record.code} حذف شود؟ این کار از بانک محلی قابل بازگشت نیست.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.repository.delete(board_id)
            self.refresh()
