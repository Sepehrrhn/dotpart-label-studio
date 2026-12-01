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



def test_recovery_presence_probe_uses_bus_address_without_string_descriptors(
    monkeypatch,
) -> None:
    import asyncio

    import libusb_package
    import usb.core
    import pymobiledevice3.usbmux as usbmux_module

    from dotpart.device.detection import probe_device_presence

    class FakeRecoveryUsbDevice:
        idProduct = 0x1281
        bus = 1
        address = 8

        @property
        def serial_number(self):
            raise AssertionError("Presence polling must not read USB string descriptors")

    async def fake_list_devices() -> list[object]:
        return []

    monkeypatch.setattr(usbmux_module, "list_devices", fake_list_devices)
    monkeypatch.setattr(libusb_package, "get_libusb1_backend", lambda: object())
    monkeypatch.setattr(
        usb.core,
        "find",
        lambda **_kwargs: [FakeRecoveryUsbDevice()],
    )

    signatures = asyncio.run(probe_device_presence())

    assert ("recovery", "Recovery", "1281", "1", "8") in signatures
