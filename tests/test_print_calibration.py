import pytest

from dotpart.printing.calibration import calibration_ticks


def test_calibration_ruler_contains_one_millimetre_ticks() -> None:
    ticks = calibration_ticks(100)
    assert len(ticks) == 101
    assert ticks[0] == (0, 5)
    assert ticks[5] == (5, 3.5)
    assert ticks[10] == (10, 5)
    assert ticks[-1] == (100, 5)


@pytest.mark.parametrize("length", [0, 9, 501])
def test_calibration_ruler_rejects_unsupported_lengths(length: int) -> None:
    with pytest.raises(ValueError):
        calibration_ticks(length)
