from dotpart.core.models import DetectedDevice
from dotpart.device.normalizer import normalize_lockdown_values


def test_normalize_lockdown_values_preserves_identifier_strings() -> None:
    values = {
        "ProductType": "iPhone15,2",
        "ProductVersion": "18.7",
        "SerialNumber": "F2L000000000",
        "InternationalMobileEquipmentIdentity": "001234567890123",
        "ModelNumber": "MQ0X3LL/A",
        "ModelNumberRegulatory": "A2890",
        "TotalDiskCapacity": 256_000_000_000,
        "UniqueChipID": 123456789,
        "DeviceClass": "iPhone",
    }
    result = normalize_lockdown_values(values, udid="00008020-EXAMPLE")
    assert result.product_type == "iPhone15,2"
    assert result.imei == "001234567890123"
    assert result.region_code == "LL/A"
    assert result.part_number == "MQ0X3LL/A"
    assert result.model_number == "A2890"
    assert result.total_disk_capacity_bytes == 256_000_000_000
    assert result.ecid == "123456789"
    assert result.connection_mode == "Normal"


def test_missing_fields_are_not_guessed() -> None:
    result = normalize_lockdown_values({"ProductType": "iPhone14,2"})
    assert result.imei is None
    assert result.region_code is None
    assert result.total_disk_capacity_bytes is None


def test_safe_dict_redacts_identifiers() -> None:
    result = DetectedDevice(
        transport="test",
        imei="001234567890123",
        serial_number="F2L000000000",
        udid="00008020-EXAMPLE",
        ecid="123456789ABCDEF",
    )
    safe = result.to_safe_dict()
    assert safe["imei"] != result.imei
    assert safe["serial_number"] != result.serial_number
    assert safe["udid"] != result.udid
    assert safe["ecid"] != result.ecid
    assert safe["product_type"] is None
