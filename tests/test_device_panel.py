from dotpart.device.presentation import card_columns_for_width, format_reported_capacity


def test_capacity_is_explicitly_reported_in_gib() -> None:
    assert format_reported_capacity(256 * (1024 ** 3)) == "256.0 GiB (گزارش دستگاه)"


def test_missing_capacity_is_not_guessed() -> None:
    assert format_reported_capacity(None) == "در دسترس نیست"


def test_invalid_negative_capacity_is_rejected() -> None:
    assert format_reported_capacity(-1) == "مقدار نامعتبر"


def test_device_cards_adapt_to_window_width() -> None:
    assert card_columns_for_width(520) == 1
    assert card_columns_for_width(900) == 2
    assert card_columns_for_width(1180) == 2
