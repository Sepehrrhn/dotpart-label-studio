from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from dotpart.database import BoardRecord


class PrintRecordsDialog(QDialog):
    """Multi-select local board records for one label batch."""

    def __init__(
        self,
        records: list[BoardRecord],
        selected_ids: set[int] | list[int] | tuple[int, ...] = (),
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("انتخاب بردها برای چاپ")
        self.setMinimumSize(620, 520)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        selected = set(selected_ids)

        root = QVBoxLayout(self)
        root.addWidget(
            QLabel("بردهایی را که باید برای آن‌ها لیبل چاپ شود انتخاب کنید.")
        )
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.list_widget.setAlternatingRowColors(True)
        for record in records:
            description = " · ".join(
                value
                for value in (
                    record.code or "",
                    record.device_name or record.product_type or "",
                    record.model_number or "",
                    record.region_code or "",
                    record.imei1 or "",
                )
                if value
            )
            item = QListWidgetItem(description or "برد بدون مشخصات")
            item.setData(Qt.ItemDataRole.UserRole, record.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked
                if record.id in selected
                else Qt.CheckState.Unchecked
            )
            self.list_widget.addItem(item)
        root.addWidget(self.list_widget, 1)

        controls = QHBoxLayout()
        select_all = QPushButton("انتخاب همه")
        select_all.clicked.connect(
            lambda: self._set_all(Qt.CheckState.Checked)
        )
        clear_all = QPushButton("پاک‌کردن انتخاب")
        clear_all.clicked.connect(
            lambda: self._set_all(Qt.CheckState.Unchecked)
        )
        controls.addWidget(select_all)
        controls.addWidget(clear_all)
        controls.addStretch(1)
        root.addLayout(controls)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

    def _set_all(self, state: Qt.CheckState) -> None:
        for index in range(self.list_widget.count()):
            self.list_widget.item(index).setCheckState(state)

    def selected_ids(self) -> list[int]:
        ids: list[int] = []
        for index in range(self.list_widget.count()):
            item = self.list_widget.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                value = item.data(Qt.ItemDataRole.UserRole)
                if value is not None:
                    ids.append(int(value))
        return ids
