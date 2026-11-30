from dotpart.core.models import DetectedDevice
from dotpart.database import BoardRecord, BoardRepository, Database


def test_database_initializes_and_migrations_are_idempotent(tmp_path) -> None:
    db_path = tmp_path / "nested" / "dotpart.sqlite3"
    database = Database(db_path)
    assert db_path.exists()
    assert database.schema_version == 1

    reopened = Database(db_path)
    assert reopened.schema_version == 1


def test_board_records_preserve_identifiers_and_separate_capacity_values(tmp_path) -> None:
    repository = BoardRepository(Database(tmp_path / "boards.sqlite3"))
    device = DetectedDevice(
        transport="usbmux/lockdown",
        product_type="iPhone15,2",
        device_name="iPhone 14 Pro",
        model_number="A2890",
        part_number="MQ0X3LL/A",
        region_code="LL/A",
        imei="001234567890123",
        serial_number="F2L000000000",
        ecid="123456789",
        total_disk_capacity_bytes=256 * (1024 ** 3),
        activation_state="Unactivated",
    )

    record = repository.create_from_device(device)
    assert record.code == "DP-000001"
    assert record.imei1 == "001234567890123"
    assert record.serial_number == "F2L000000000"
    assert record.region_code == "LL/A"
    assert record.marketed_capacity_gb is None
    assert record.reported_capacity_bytes == 256 * (1024 ** 3)
    assert record.status == "icloud_locked"


def test_board_search_update_and_delete(tmp_path) -> None:
    repository = BoardRepository(Database(tmp_path / "boards.sqlite3"))
    record = repository.create(
        BoardRecord(
            device_name="iPhone 13 Pro",
            product_type="iPhone14,2",
            imei1="000123456789012",
            region_code="LL/A",
        )
    )

    found = repository.list_records(search="000123")
    assert len(found) == 1
    assert found[0].id == record.id

    updated = repository.update(
        record.id, status="reviewed", marketed_capacity_gb=256
    )
    assert updated.status == "reviewed"
    assert updated.marketed_capacity_gb == 256
    assert updated.updated_at >= record.updated_at

    assert repository.delete(record.id) is True
    assert repository.get(record.id) is None
    assert repository.count() == 0


def test_update_rejects_unknown_fields_and_missing_ids(tmp_path) -> None:
    repository = BoardRepository(Database(tmp_path / "boards.sqlite3"))
    record = repository.create(BoardRecord(device_name="Test"))

    try:
        repository.update(record.id, table_name="other")
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown update fields must be rejected.")

    try:
        repository.update(9999, status="reviewed")
    except KeyError:
        pass
    else:
        raise AssertionError("Updating a missing record must raise KeyError.")
