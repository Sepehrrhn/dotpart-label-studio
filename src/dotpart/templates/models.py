from __future__ import annotations

import math
import re
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any


ELEMENT_TYPES = frozenset({"text", "rect", "line", "image", "qrcode", "barcode"})
_ALIGNMENTS = frozenset({"left", "center", "right"})


@dataclass(slots=True)
class LabelElement:
    """One editable object on a label canvas. All geometry is in millimetres."""

    element_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    element_type: str = "text"
    x_mm: float = 1.0
    y_mm: float = 1.0
    width_mm: float = 10.0
    height_mm: float = 4.0
    text: str = ""
    field: str | None = None
    font_family: str = "Arial"
    font_size_pt: float = 7.0
    bold: bool = False
    alignment: str = "left"
    text_color: str = "#111111"
    fill_color: str = "#ffffff"
    border_color: str = "#111111"
    border_width_mm: float = 0.0
    rotation_deg: float = 0.0
    image_path: str | None = None
    qr_error: str = "M"
    barcode_type: str = "code128"
    visible: bool = True

    def validate(self, page_width_mm: float, page_height_mm: float) -> None:
        if not self.element_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", self.element_id):
            raise ValueError("element_id contains unsupported characters.")
        if self.element_type not in ELEMENT_TYPES:
            raise ValueError(f"Unsupported label element type: {self.element_type}")
        numeric = (
            self.x_mm,
            self.y_mm,
            self.width_mm,
            self.height_mm,
            self.font_size_pt,
            self.border_width_mm,
            self.rotation_deg,
        )
        if not all(math.isfinite(float(value)) for value in numeric):
            raise ValueError("Element geometry and font metrics must be finite numbers.")
        if self.x_mm < 0 or self.y_mm < 0:
            raise ValueError("Element position cannot be negative.")
        if self.width_mm <= 0 or self.height_mm <= 0:
            raise ValueError("Element width and height must be greater than zero.")
        if self.x_mm + self.width_mm > page_width_mm + 0.001:
            raise ValueError("Element extends beyond the right edge of the label.")
        if self.y_mm + self.height_mm > page_height_mm + 0.001:
            raise ValueError("Element extends beyond the bottom edge of the label.")
        if self.font_size_pt <= 0 or self.font_size_pt > 200:
            raise ValueError("Font size must be between 0 and 200 pt.")
        if self.border_width_mm < 0 or self.border_width_mm > 10:
            raise ValueError("Border width must be between 0 and 10 mm.")
        if self.alignment not in _ALIGNMENTS:
            raise ValueError(f"Unsupported text alignment: {self.alignment}")
        if self.qr_error not in {"L", "M", "Q", "H"}:
            raise ValueError("QR error correction must be L, M, Q or H.")
        if self.element_type == "image" and not self.image_path:
            raise ValueError("An image element requires image_path.")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LabelElement:
        allowed = set(cls.__dataclass_fields__)
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"Unknown element properties: {', '.join(sorted(unknown))}")
        return cls(**data)


@dataclass(slots=True)
class LabelTemplate:
    """Versioned label template with physical page dimensions in millimetres."""

    template_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "New label"
    width_mm: float = 30.0
    height_mm: float = 20.0
    background: str = "#ffffff"
    schema_version: int = 1
    elements: list[LabelElement] = field(default_factory=list)

    def validate(self) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", self.template_id):
            raise ValueError("template_id contains unsupported characters.")
        if not self.name.strip():
            raise ValueError("Template name cannot be empty.")
        if self.schema_version != 1:
            raise ValueError(f"Unsupported template schema version: {self.schema_version}")
        if not math.isfinite(self.width_mm) or not math.isfinite(self.height_mm):
            raise ValueError("Template dimensions must be finite numbers.")
        if not (5 <= self.width_mm <= 500 and 5 <= self.height_mm <= 500):
            raise ValueError("Template dimensions must be between 5 and 500 mm.")
        element_ids: set[str] = set()
        for element in self.elements:
            element.validate(self.width_mm, self.height_mm)
            if element.element_id in element_ids:
                raise ValueError(f"Duplicate element_id: {element.element_id}")
            element_ids.add(element.element_id)

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "schema_version": self.schema_version,
            "template_id": self.template_id,
            "name": self.name,
            "width_mm": self.width_mm,
            "height_mm": self.height_mm,
            "background": self.background,
            "elements": [asdict(element) for element in self.elements],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LabelTemplate:
        allowed = {
            "schema_version",
            "template_id",
            "name",
            "width_mm",
            "height_mm",
            "background",
            "elements",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"Unknown template properties: {', '.join(sorted(unknown))}")
        elements = [
            LabelElement.from_dict(item) for item in data.get("elements", [])
        ]
        template = cls(
            template_id=data.get("template_id", uuid.uuid4().hex),
            name=data.get("name", "Imported label"),
            width_mm=float(data.get("width_mm", 30.0)),
            height_mm=float(data.get("height_mm", 20.0)),
            background=data.get("background", "#ffffff"),
            schema_version=int(data.get("schema_version", 1)),
            elements=elements,
        )
        template.validate()
        return template
