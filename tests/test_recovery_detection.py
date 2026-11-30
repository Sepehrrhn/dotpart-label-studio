from dataclasses import dataclass

from dotpart.device.recovery import parse_irecv_serial_descriptor, normalize_irecv_values


@dataclass
class FakeDeviceProfile:
    chip_id: int
    board_id: int
    product_type: str
    hardware_model: str
    display_name: str


def test_parse_irecv_serial_descriptor() -> None:
    result = parse_irecv_serial_descriptor(
        "CPID:8010 CPRV:11 CPFM:03 SCEP:01 BDID:0C ECID:00123456789ABC "
        "IBFL:3C SRTG:[iBoot-7459.140.15]"
    )
    assert result["CPID"] == "8010"
    assert result["BDID"] == "0C"
    assert result["ECID"] == "00123456789ABC"
    assert result["SRTG"] == "iBoot-7459.140.15"


def test_recovery_snapshot_matches_hardware_profile_without_guessing_user_fields() -> None:
    profiles = [
        FakeDeviceProfile(
            chip_id=0x8010,
            board_id=0x0C,
            product_type="iPhone10,6",
            hardware_model="D221AP",
            display_name="iPhone X",
        )
    ]
    result = normalize_irecv_values(
        {"CPID": "8010", "BDID": "0C", "ECID": "00123456789ABC", "SRTG": "iBoot"},
        connection_mode="Recovery",
        device_profiles=profiles,
    )

    assert result.product_type == "iPhone10,6"
    assert result.hardware_model == "D221AP"
    assert result.device_name == "iPhone X"
    assert result.ecid == str(int("00123456789ABC", 16))
    assert result.connection_mode == "Recovery"
    assert result.imei is None
    assert result.region_code is None
    assert result.total_disk_capacity_bytes is None


def test_unknown_recovery_hardware_keeps_raw_identifiers_without_guessing_model() -> None:
    result = normalize_irecv_values(
        {"CPID": "FFFF", "BDID": "FF", "ECID": "000000000001"},
        connection_mode="DFU",
        device_profiles=[],
    )
    assert result.product_type is None
    assert result.hardware_model is None
    assert result.connection_mode == "DFU"
    assert result.ecid == "1"
