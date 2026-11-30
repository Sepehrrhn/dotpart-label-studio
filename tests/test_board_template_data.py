from dotpart.database import BoardRecord


def test_board_record_template_data_uses_confirmed_capacity_only() -> None:
    record = BoardRecord(
        id=125,
        device_name="iPhone 14 Pro",
        product_type="iPhone15,2",
        model_number="A2890",
        part_number="MQ0X3LL/A",
        region_code="LL/A",
        imei1="001234567890123",
        serial_number="F2L000000000",
        marketed_capacity_gb=None,
        reported_capacity_bytes=256 * (1024 ** 3),
    )
    data = record.to_template_data()
    assert data["board_code"] == "DP-000125"
    assert data["imei"] == "001234567890123"
    assert data["capacity_gb"] == ""
    assert data["reported_capacity_bytes"] == str(256 * (1024 ** 3))

    confirmed = BoardRecord(id=126, marketed_capacity_gb=256)
    assert confirmed.to_template_data()["capacity_gb"] == "256GB"
