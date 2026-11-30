from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dotpart.core.models import utc_now_iso
from dotpart.core.paths import database_path


SCHEMA_VERSION = 1

_SCHEMA_V1 = (
    """
    CREATE TABLE boards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL DEFAULT 'iphone_logic_board',
        status TEXT NOT NULL DEFAULT 'icloud_locked',
        device_name TEXT,
        product_type TEXT,
        product_version TEXT,
        model_number TEXT,
        part_number TEXT,
        region_code TEXT,
        marketed_capacity_gb INTEGER
            CHECK (marketed_capacity_gb IS NULL OR marketed_capacity_gb > 0),
        reported_capacity_bytes INTEGER
            CHECK (reported_capacity_bytes IS NULL OR reported_capacity_bytes >= 0),
        imei1 TEXT,
        imei2 TEXT,
        serial_number TEXT,
        ecid TEXT,
        activation_state TEXT,
        transport TEXT,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX idx_boards_imei1 ON boards(imei1)",
    "CREATE INDEX idx_boards_imei2 ON boards(imei2)",
    "CREATE INDEX idx_boards_serial ON boards(serial_number)",
    "CREATE INDEX idx_boards_ecid ON boards(ecid)",
    "CREATE INDEX idx_boards_product_type ON boards(product_type)",
    "CREATE INDEX idx_boards_created_at ON boards(created_at)",
)


class Database:
    """SQLite database stored in the current Windows user's local application data."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
            ).fetchone()
            current_version = int(row["version"])
            if current_version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema {current_version} is newer than this app supports "
                    f"({SCHEMA_VERSION})."
                )
            if current_version < 1:
                for statement in _SCHEMA_V1:
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (1, utc_now_iso()),
                )

    @property
    def schema_version(self) -> int:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
            ).fetchone()
            return int(row["version"])
