from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(slots=True)
class DetectedDevice:
    """Normalized, read-only snapshot of information exposed by an iOS device."""

    transport: str
    udid: str | None = None
    product_type: str | None = None
    product_version: str | None = None
    device_name: str | None = None
    model_number: str | None = None
    part_number: str | None = None
    serial_number: str | None = None
    imei: str | None = None
    imei2: str | None = None
    region_code: str | None = None
    total_disk_capacity_bytes: int | None = None
    ecid: str | None = None
    device_class: str | None = None
    activation_state: str | None = None
    raw_keys_available: list[str] = field(default_factory=list)
    detected_at: str = field(default_factory=utc_now_iso)
    warnings: list[str] = field(default_factory=list)

    def to_safe_dict(self) -> dict[str, Any]:
        """Return diagnostic fields with identifiers redacted."""
        data = self.__dict__.copy() if hasattr(self, "__dict__") else {
            name: getattr(self, name) for name in self.__dataclass_fields__
        }
        data["imei"] = _redact_identifier(self.imei)
        data["imei2"] = _redact_identifier(self.imei2)
        data["serial_number"] = _redact_identifier(self.serial_number)
        data["udid"] = _redact_identifier(self.udid)
        data["ecid"] = _redact_identifier(self.ecid)
        return data


def _redact_identifier(value: str | None) -> str | None:
    if not value:
        return value
    if len(value) <= 6:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 6)}{value[-3:]}"
