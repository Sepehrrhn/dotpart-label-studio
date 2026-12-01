from pathlib import Path

from dotpart.database import BoardRecord, BoardRepository, Database
from dotpart.dataio import export_csv, export_xlsx, import_csv, import_xlsx


def _sample_records() -> list[BoardRecord]:
    return [
        BoardRecord(
            device_name="iPhone 14 Pro",
            product_type="iPhone15,2",
            model_number="A2890",
            part_number="MQ0X3LL/A",
            region_code="LL/A",
            imei1="001234567890123",
            serial_number="F2L000000000",
            marketed_capacity_gb=256,
            notes="برد تست",
        )
    ]


def test_csv_round_trip_preserves_leading_zero_identifiers(tmp_path: Path) -> None:
    export_path = tmp_path / "boards.csv"
    assert export_csv(_sample_records(), export_path) == 1

    repository = BoardRepository(Database(tmp_path / "import.sqlite3"))
    summary = import_csv(export_path, repository)
    imported = repository.list_records()

    assert summary.created == 1
    assert summary.duplicates == 0
    assert summary.failed == 0
    assert imported[0].imei1 == "001234567890123"
    assert imported[0].serial_number == "F2L000000000"
    assert imported[0].marketed_capacity_gb == 256


def test_xlsx_round_trip_keeps_imei_as_text_and_skips_duplicate(tmp_path: Path) -> None:
    export_path = tmp_path / "boards.xlsx"
    assert export_xlsx(_sample_records(), export_path) == 1

    repository = BoardRepository(Database(tmp_path / "import.sqlite3"))
    first = import_xlsx(export_path, repository)
    second = import_xlsx(export_path, repository)

    assert first.created == 1
    assert second.created == 0
    assert second.duplicates == 1
    assert repository.count() == 1
    assert repository.list_records()[0].imei1 == "001234567890123"


def test_invalid_integer_rows_are_reported_and_do_not_stop_import(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad.csv"
    csv_path.write_text(
        "device_name,imei1,marketed_capacity_gb\n"
        "iPhone 14,001234567890123,256\n"
        "iPhone 15,009876543210987,not-a-number\n",
        encoding="utf-8-sig",
    )
    repository = BoardRepository(Database(tmp_path / "import.sqlite3"))
    summary = import_csv(csv_path, repository)

    assert summary.created == 1
    assert summary.failed == 1
    assert repository.count() == 1
