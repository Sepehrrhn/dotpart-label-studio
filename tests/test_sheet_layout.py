import pytest

from dotpart.printing.sheet import SheetLayout


def test_a4_fit_grid_for_30_by_20_mm_labels() -> None:
    layout = SheetLayout(
        page_width_mm=210,
        page_height_mm=297,
        margin_left_mm=5,
        margin_right_mm=5,
        margin_top_mm=5,
        margin_bottom_mm=5,
        gap_x_mm=2,
        gap_y_mm=2,
    )
    columns, rows = layout.fit_grid(30, 20)
    assert columns == 6
    assert rows == 13
    assert columns * rows == 78
    assert layout.cell_rect(0, 30, 20) == (5, 5, 30, 20)


def test_custom_grid_rejects_labels_outside_printable_area() -> None:
    layout = SheetLayout(columns=7, rows=13)
    with pytest.raises(ValueError, match="exceeds"):
        layout.fit_grid(30, 20)


def test_sheet_cell_index_is_bounded() -> None:
    layout = SheetLayout(columns=2, rows=2)
    with pytest.raises(IndexError):
        layout.cell_rect(4, 30, 20)
