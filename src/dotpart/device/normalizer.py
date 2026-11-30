from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from dotpart.core.models import DetectedDevice


def _first(values: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        value = values.get(key)
        if value not in (None, "", b""):
            return value
    return None


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _region_from_part_number(part_number: Any) -> str | None:
    if not isinstance(part_number, str):
        return None
    match = re.search(r"([A-Z]{1,3}/A)$", part_number.strip().upper())
    return match.group(1) if match else None


def normalize_lockdown_values(values: Mapping[str, Any], *, udid: str | None = None) -> DetectedDevice:
    """Map public Lockdown values to our internal device model.

    A missing value is deliberately left blank. The app must not infer the IMEI,
    sales region, or marketed capacity from the product name.
    """
    keys = sorted(str(key) for key in values)
    ecid = _first(values, "UniqueChipID", "ECID")
    if ecid is not None:
        ecid = str(ecid)

    part_number = _first(values, "ModelNumber")
    region_code = _first(values, "RegionInfo", "RegionCode") or _region_from_part_number(part_number)

    return DetectedDevice(
        transport="usbmux/lockdown",
        udid=udid or _first(values, "UniqueDeviceID"),
        product_type=_first(values, "ProductType"),
        product_version=_first(values, "ProductVersion"),
        device_name=_first(values, "DeviceName", "MarketingName"),
        model_number=_first(values, "ModelNumberRegulatory", "RegulatoryModelNumber"),
        part_number=part_number,
        serial_number=_first(values, "SerialNumber"),
        imei=_first(values, "InternationalMobileEquipmentIdentity", "IMEI"),
        imei2=_first(values, "InternationalMobileEquipmentIdentity2", "IMEI2"),
        region_code=region_code,
        total_disk_capacity_bytes=_as_int(_first(values, "TotalDiskCapacity")),
        ecid=ecid,
        device_class=_first(values, "DeviceClass"),
        activation_state=_first(values, "ActivationState"),
        connection_mode="Normal",
        raw_keys_available=keys,
    )
