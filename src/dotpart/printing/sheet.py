from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(slots=True)
class SheetLayout:
    """Physical sheet and grid layout. All measurements are millimetres."""

    page_width_mm: float = 210.0
    page_height_mm: float = 297.0
    margin_left_mm: float = 5.0
    margin_top_mm: float = 5.0
    margin_right_mm: float = 5.0
    margin_bottom_mm: float = 5.0
    gap_x_mm: float = 2.0
    gap_y_mm: float = 2.0
    columns: int = 0
    rows: int = 0

    def validate(self) -> None:
        numeric = (
            self.page_width_mm,
            self.page_height_mm,
            self.margin_left_mm,
            self.margin_top_mm,
            self.margin_right_mm,
            self.margin_bottom_mm,
            self.gap_x_mm,
            self.gap_y_mm,
        )
        if not all(math.isfinite(value) for value in numeric):
            raise ValueError("Sheet dimensions must be finite numbers.")
        if self.page_width_mm <= 0 or self.page_height_mm <= 0:
            raise ValueError("Sheet page dimensions must be greater than zero.")
        if any(value < 0 for value in numeric[2:]):
            raise ValueError("Sheet margins and gaps cannot be negative.")
        if self.margin_left_mm + self.margin_right_mm >= self.page_width_mm:
            raise ValueError("Horizontal margins leave no printable area.")
        if self.margin_top_mm + self.margin_bottom_mm >= self.page_height_mm:
            raise ValueError("Vertical margins leave no printable area.")
        if self.columns < 0 or self.rows < 0:
            raise ValueError("Grid rows and columns cannot be negative.")

    def fit_grid(self, label_width_mm: float, label_height_mm: float) -> tuple[int, int]:
        self.validate()
        if label_width_mm <= 0 or label_height_mm <= 0:
            raise ValueError("Label dimensions must be greater than zero.")
        available_width = self.page_width_mm - self.margin_left_mm - self.margin_right_mm
        available_height = self.page_height_mm - self.margin_top_mm - self.margin_bottom_mm
        auto_columns = int((available_width + self.gap_x_mm) // (label_width_mm + self.gap_x_mm))
        auto_rows = int((available_height + self.gap_y_mm) // (label_height_mm + self.gap_y_mm))
        columns = self.columns or auto_columns
        rows = self.rows or auto_rows
        if columns < 1 or rows < 1:
            raise ValueError("The selected label size does not fit on the sheet.")
        used_width = columns * label_width_mm + (columns - 1) * self.gap_x_mm
        used_height = rows * label_height_mm + (rows - 1) * self.gap_y_mm
        if used_width > available_width + 0.001 or used_height > available_height + 0.001:
            raise ValueError("The selected row/column count exceeds the printable sheet area.")
        return columns, rows

    def cell_rect(
        self, index: int, label_width_mm: float, label_height_mm: float
    ) -> tuple[float, float, float, float]:
        columns, rows = self.fit_grid(label_width_mm, label_height_mm)
        if index < 0 or index >= columns * rows:
            raise IndexError("Sheet cell index is outside the configured grid.")
        row, column = divmod(index, columns)
        x = self.margin_left_mm + column * (label_width_mm + self.gap_x_mm)
        y = self.margin_top_mm + row * (label_height_mm + self.gap_y_mm)
        return x, y, label_width_mm, label_height_mm
