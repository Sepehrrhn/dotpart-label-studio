import pytest

from dotpart.printing.profiles import PrinterCalibration, PrinterProfileRepository


def test_printer_calibration_calculates_independent_axis_scale() -> None:
    profile = PrinterCalibration.from_measured_rulers(
        "HP LaserJet",
        measured_x_mm=99.0,
        measured_y_mm=100.5,
        offset_x_mm=0.5,
        offset_y_mm=-0.25,
    )
    assert profile.scale_x_percent == pytest.approx(100 / 99 * 100)
    assert profile.scale_y_percent == pytest.approx(100 / 100.5 * 100)
    assert profile.offset_x_mm == 0.5
    assert profile.offset_y_mm == -0.25


def test_printer_profile_is_saved_and_loaded_by_printer_name(tmp_path) -> None:
    repository = PrinterProfileRepository(tmp_path)
    profile = PrinterCalibration.from_measured_rulers(
        "HP LaserJet M404",
        measured_x_mm=99.8,
        measured_y_mm=100.0,
    )
    saved = repository.save(profile)
    loaded = repository.load("HP LaserJet M404")

    assert saved.exists()
    assert loaded.printer_name == profile.printer_name
    assert loaded.scale_x_percent == pytest.approx(profile.scale_x_percent)
    assert loaded.scale_y_percent == 100.0


def test_invalid_measurement_or_extreme_scale_is_rejected() -> None:
    with pytest.raises(ValueError):
        PrinterCalibration.from_measured_rulers("Printer", 0, 100)
    with pytest.raises(ValueError):
        PrinterCalibration.from_measured_rulers("Printer", 80, 100)
