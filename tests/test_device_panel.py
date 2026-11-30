from dotpart.device.presentation import format_reported_capacity


def test_capacity_is_explicitly_reported_in_gib() -> None:
    assert format_reported_capacity(256 * (1024 ** 3)) == "256.0 GiB (گزارش دستگاه)"


def test_missing_capacity_is_not_guessed() -> None:
    assert format_reported_capacity(None) == "در دسترس نیست"


def test_invalid_negative_capacity_is_rejected() -> None:
    assert format_reported_capacity(-1) == "مقدار نامعتبر"
