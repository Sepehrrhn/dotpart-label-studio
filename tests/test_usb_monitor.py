from dotpart.device.monitor import presence_delta


def test_first_probe_reports_devices_already_connected() -> None:
    assert presence_delta({("normal", "USB", "device-a")}, None) == (
        {("normal", "USB", "device-a")},
        set(),
    )


def test_same_device_does_not_trigger_a_scan_on_every_poll() -> None:
    signature = ("normal", "USB", "device-a")
    assert presence_delta({signature}, {signature}) == (set(), set())


def test_reconnected_device_is_reported_after_an_empty_probe() -> None:
    signature = ("normal", "USB", "device-a")
    assert presence_delta(set(), {signature}) == (set(), {signature})
    assert presence_delta({signature}, set()) == ({signature}, set())


def test_recovery_mode_change_is_seen_as_remove_and_add() -> None:
    normal = ("normal", "USB", "device-a")
    recovery = ("recovery", "Recovery", "1280", "ECID-123")
    assert presence_delta({recovery}, {normal}) == ({recovery}, {normal})


def test_multiple_new_devices_are_reported_without_repeating_known_ones() -> None:
    known = ("normal", "USB", "device-a")
    new = ("recovery", "DFU", "1227", "")
    assert presence_delta({known, new}, {known}) == ({new}, set())
