from __future__ import annotations

import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotpart.core.paths import user_data_dir


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass(slots=True)
class PrinterCalibration:
    """Per-printer scale and translation correction, independent on each axis."""

    printer_name: str
    scale_x_percent: float = 100.0
    scale_y_percent: float = 100.0
    offset_x_mm: float = 0.0
    offset_y_mm: float = 0.0
    updated_at: str = ""

    def validate(self) -> None:
        if not self.printer_name.strip():
            raise ValueError("Printer name cannot be empty.")
        values = (
            self.scale_x_percent,
            self.scale_y_percent,
            self.offset_x_mm,
            self.offset_y_mm,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Printer calibration values must be finite numbers.")
        if not (90 <= self.scale_x_percent <= 110):
            raise ValueError("Horizontal scale correction must be between 90% and 110%.")
        if not (90 <= self.scale_y_percent <= 110):
            raise ValueError("Vertical scale correction must be between 90% and 110%.")
        if not (-30 <= self.offset_x_mm <= 30):
            raise ValueError("Horizontal offset must be between -30 and 30 mm.")
        if not (-30 <= self.offset_y_mm <= 30):
            raise ValueError("Vertical offset must be between -30 and 30 mm.")

    @classmethod
    def from_measured_rulers(
        cls,
        printer_name: str,
        measured_x_mm: float,
        measured_y_mm: float,
        *,
        target_length_mm: float = 100.0,
        offset_x_mm: float = 0.0,
        offset_y_mm: float = 0.0,
    ) -> PrinterCalibration:
        """Calculate scale percentages from measured physical ruler lengths."""
        if not math.isfinite(target_length_mm) or target_length_mm <= 0:
            raise ValueError("Target ruler length must be a positive finite number.")
        if not math.isfinite(measured_x_mm) or measured_x_mm <= 0:
            raise ValueError("Measured horizontal ruler length must be a positive finite number.")
        if not math.isfinite(measured_y_mm) or measured_y_mm <= 0:
            raise ValueError("Measured vertical ruler length must be a positive finite number.")
        profile = cls(
            printer_name=printer_name,
            scale_x_percent=target_length_mm / measured_x_mm * 100.0,
            scale_y_percent=target_length_mm / measured_y_mm * 100.0,
            offset_x_mm=offset_x_mm,
            offset_y_mm=offset_y_mm,
            updated_at=_now_iso(),
        )
        profile.validate()
        return profile

    @property
    def scale_x(self) -> float:
        return self.scale_x_percent / 100.0

    @property
    def scale_y(self) -> float:
        return self.scale_y_percent / 100.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PrinterCalibration:
        allowed = set(cls.__dataclass_fields__)
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"Unknown printer calibration properties: {', '.join(sorted(unknown))}")
        profile = cls(**data)
        profile.validate()
        return profile


class PrinterProfileRepository:
    """Atomic per-user JSON profile storage keyed by the exact printer name."""

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root is not None else user_data_dir() / "printers"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _filename(printer_name: str) -> str:
        if not printer_name or not printer_name.strip():
            raise ValueError("Printer name cannot be empty.")
        import hashlib

        digest = hashlib.sha256(printer_name.strip().encode("utf-8")).hexdigest()
        return f"{digest}.json"

    def load(self, printer_name: str) -> PrinterCalibration:
        path = self.root / self._filename(printer_name)
        if not path.exists():
            return PrinterCalibration(printer_name=printer_name.strip())
        with path.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
        if not isinstance(payload, dict):
            raise TypeError("Printer profile JSON must contain an object.")
        profile = PrinterCalibration.from_dict(payload)
        if profile.printer_name != printer_name.strip():
            raise ValueError("Printer profile key does not match the selected printer.")
        return profile

    def save(self, profile: PrinterCalibration) -> Path:
        profile.validate()
        if not profile.updated_at:
            profile.updated_at = _now_iso()
        destination = self.root / self._filename(profile.printer_name)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".printer-profile.",
            suffix=".tmp",
            dir=destination.parent,
            text=True,
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(asdict(profile), stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, destination)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        return destination
