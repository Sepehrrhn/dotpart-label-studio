from __future__ import annotations


def format_reported_capacity(value: int | None) -> str:
    """Format device-reported bytes without claiming a guaranteed retail capacity."""
    if value is None:
        return "در دسترس نیست"
    if value < 0:
        return "مقدار نامعتبر"
    gib = value / (1024 ** 3)
    return f"{gib:.1f} GiB (گزارش دستگاه)"



def card_columns_for_width(width: int) -> int:
    """Choose a field-card grid that avoids horizontal scrolling on normal windows."""
    if width < 760:
        return 1
    return 2



def field_columns_for_width(width: int) -> int:
    """Choose the number of fields per row inside a device card."""
    if width >= 980:
        return 4
    if width >= 680:
        return 3
    return 2
