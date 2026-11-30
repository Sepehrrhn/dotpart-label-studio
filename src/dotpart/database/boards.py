from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from dotpart.core.models import DetectedDevice, utc_now_iso
from dotpart.database.db import Database


@dataclass(slots=True)
class BoardRecord:
    """A locally managed board record.

    marketed_capacity_gb is a manually confirmed commercial capacity.
    reported_capacity_bytes is the raw value exposed by Lockdown and is kept
    separately so the application never turns it into a retail capacity by guess.
    """

    id: int | None = None
    category: str = "iphone_logic_board"
    status: str = "icloud_locked"
    device_name: str | None = None
    product_type: str | None = None
    product_version: str | None = None
    model_number: str | None = None
    part_number: str | None = None
    region_code: str | None = None
    marketed_capacity_gb: int | None = None
    reported_capacity_bytes: int | None = None
    imei1: str | None = None
    imei2: str | None = None
    serial_number: str | None = None
    ecid: str | None = None
    activation_state: str | None = None
    transport: str | None = None
    notes: str = ""
    created_at: str | None = None
    updated_at: str | None = None

    @property
    def code(self) -> str | None:
        return f"DP-{self.id:06d}" if self.id is not None else None

    def to_template_data(self) -> dict[str, str]:
        """Return safe, explicit template bindings for a label.

        Commercial capacity comes only from the manually confirmed field.
        Raw device bytes are exposed under a separate binding and never converted
        into a marketed GB value.
        """
        capacity = (
            f"{self.marketed_capacity_gb}GB"
            if self.marketed_capacity_gb is not None
            else ""
        )
        return {
            "board_code": self.code or "",
            "category": self.category,
            "status": self.status,
            "device_name": self.device_name or "",
            "product_type": self.product_type or "",
            "product_version": self.product_version or "",
            "model_number": self.model_number or "",
            "part_number": self.part_number or "",
            "region_code": self.region_code or "",
            "capacity_gb": capacity,
            "reported_capacity_bytes": (
                str(self.reported_capacity_bytes)
                if self.reported_capacity_bytes is not None
                else ""
            ),
            "imei": self.imei1 or "",
            "imei2": self.imei2 or "",
            "serial_number": self.serial_number or "",
            "ecid": self.ecid or "",
            "activation_state": self.activation_state or "",
            "transport": self.transport or "",
            "notes": self.notes,
        }


class BoardRepository:
    """CRUD operations for locally stored iPhone board records."""

    _EDITABLE_FIELDS = frozenset(
        {
            "category",
            "status",
            "device_name",
            "product_type",
            "product_version",
            "model_number",
            "part_number",
            "region_code",
            "marketed_capacity_gb",
            "reported_capacity_bytes",
            "imei1",
            "imei2",
            "serial_number",
            "ecid",
            "activation_state",
            "transport",
            "notes",
        }
    )

    _COLUMNS = (
        "category",
        "status",
        "device_name",
        "product_type",
        "product_version",
        "model_number",
        "part_number",
        "region_code",
        "marketed_capacity_gb",
        "reported_capacity_bytes",
        "imei1",
        "imei2",
        "serial_number",
        "ecid",
        "activation_state",
        "transport",
        "notes",
        "created_at",
        "updated_at",
    )

    def __init__(self, database: Database | None = None) -> None:
        self.database = database or Database()

    @staticmethod
    def _from_row(row: sqlite3.Row | None) -> BoardRecord | None:
        return BoardRecord(**dict(row)) if row is not None else None

    def create(self, record: BoardRecord) -> BoardRecord:
        if record.id is not None:
            raise ValueError("A new board record must not already have a database ID.")

        now = utc_now_iso()
        values: dict[str, Any] = {
            field: getattr(record, field) for field in self._EDITABLE_FIELDS
        }
        values["created_at"] = now
        values["updated_at"] = now
        placeholders = ", ".join("?" for _ in self._COLUMNS)
        column_sql = ", ".join(self._COLUMNS)

        with self.database.connection() as connection:
            cursor = connection.execute(
                f"INSERT INTO boards ({column_sql}) VALUES ({placeholders})",
                [values[column] for column in self._COLUMNS],
            )
            board_id = int(cursor.lastrowid)

        result = self.get(board_id)
        if result is None:
            raise RuntimeError("The board record was inserted but could not be read back.")
        return result

    def create_from_device(
        self,
        device: DetectedDevice,
        *,
        category: str = "iphone_logic_board",
        status: str = "icloud_locked",
        notes: str = "",
    ) -> BoardRecord:
        """Create a board record from a scan without guessing missing fields."""
        return self.create(
            BoardRecord(
                category=category,
                status=status,
                device_name=device.device_name,
                product_type=device.product_type,
                product_version=device.product_version,
                model_number=device.model_number,
                part_number=device.part_number,
                region_code=device.region_code,
                reported_capacity_bytes=device.total_disk_capacity_bytes,
                imei1=device.imei,
                imei2=device.imei2,
                serial_number=device.serial_number,
                ecid=device.ecid,
                activation_state=device.activation_state,
                transport=device.transport,
                notes=notes,
            )
        )

    def get(self, board_id: int) -> BoardRecord | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM boards WHERE id = ?", (board_id,)
            ).fetchone()
        return self._from_row(row)

    def list_records(
        self, *, search: str | None = None, limit: int = 500
    ) -> list[BoardRecord]:
        if limit < 1 or limit > 5000:
            raise ValueError("limit must be between 1 and 5000.")

        with self.database.connection() as connection:
            if search and search.strip():
                term = f"%{search.strip()}%"
                rows = connection.execute(
                    """
                    SELECT * FROM boards
                    WHERE device_name LIKE ?
                       OR product_type LIKE ?
                       OR model_number LIKE ?
                       OR part_number LIKE ?
                       OR region_code LIKE ?
                       OR imei1 LIKE ?
                       OR imei2 LIKE ?
                       OR serial_number LIKE ?
                       OR ecid LIKE ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (term, term, term, term, term, term, term, term, term, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM boards ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()

        return [
            record
            for row in rows
            if (record := self._from_row(row)) is not None
        ]

    def update(self, board_id: int, **changes: Any) -> BoardRecord:
        if not changes:
            current = self.get(board_id)
            if current is None:
                raise KeyError(f"Board record {board_id} does not exist.")
            return current

        invalid = set(changes) - self._EDITABLE_FIELDS
        if invalid:
            raise ValueError(f"Fields cannot be updated: {', '.join(sorted(invalid))}")

        changes["updated_at"] = utc_now_iso()
        assignments = ", ".join(f"{field} = ?" for field in changes)
        values = [*changes.values(), board_id]

        with self.database.connection() as connection:
            cursor = connection.execute(
                f"UPDATE boards SET {assignments} WHERE id = ?", values
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Board record {board_id} does not exist.")

        result = self.get(board_id)
        if result is None:
            raise RuntimeError("The updated board record could not be read back.")
        return result

    def delete(self, board_id: int) -> bool:
        with self.database.connection() as connection:
            cursor = connection.execute("DELETE FROM boards WHERE id = ?", (board_id,))
            return cursor.rowcount > 0

    def find_duplicate_by_identifiers(
        self,
        *,
        imei1: str | None = None,
        imei2: str | None = None,
        serial_number: str | None = None,
        ecid: str | None = None,
    ) -> BoardRecord | None:
        """Find an existing board matching any non-empty unique hardware identifier."""
        conditions: list[str] = []
        values: list[str] = []
        for column, value in (
            ("imei1", imei1),
            ("imei2", imei2),
            ("serial_number", serial_number),
            ("ecid", ecid),
        ):
            normalized = value.strip() if value else ""
            if normalized:
                conditions.append(f"{column} = ?")
                values.append(normalized)
        if not conditions:
            return None

        query = "SELECT * FROM boards WHERE " + " OR ".join(conditions) + " ORDER BY id ASC LIMIT 1"
        with self.database.connection() as connection:
            row = connection.execute(query, values).fetchone()
        return self._from_row(row)

    def count(self) -> int:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM boards"
            ).fetchone()
        return int(row["count"])
