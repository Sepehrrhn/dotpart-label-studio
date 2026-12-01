from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import ClassVar, Self

from dotpart.device.detection import detect_normal_mode_devices


class FakeLockdown:
    all_values: ClassVar[dict[str, str]] = {"ProductType": "iPhone14,2"}

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None


def test_automatic_scan_never_requests_pairing(monkeypatch) -> None:
    import pymobiledevice3.lockdown as lockdown_module
    import pymobiledevice3.usbmux as usbmux_module

    calls: list[dict[str, object]] = []

    async def fake_list_devices() -> list[object]:
        return [SimpleNamespace(serial="TEST-UDID", is_usb=True, connection_type="USB")]

    async def fake_create_using_usbmux(**kwargs: object) -> FakeLockdown:
        calls.append(kwargs)
        return FakeLockdown()

    monkeypatch.setattr(usbmux_module, "list_devices", fake_list_devices)
    monkeypatch.setattr(lockdown_module, "create_using_usbmux", fake_create_using_usbmux)

    result = asyncio.run(detect_normal_mode_devices())

    assert result.devices[0].product_type == "iPhone14,2"
    assert calls[0]["autopair"] is False
    assert calls[0]["pair_timeout"] == 0


def test_pairing_is_only_requested_when_user_invokes_explicit_flow(monkeypatch) -> None:
    import pymobiledevice3.lockdown as lockdown_module
    import pymobiledevice3.usbmux as usbmux_module

    calls: list[dict[str, object]] = []

    async def fake_list_devices() -> list[object]:
        return [SimpleNamespace(serial="TEST-UDID", is_usb=True, connection_type="USB")]

    async def fake_create_using_usbmux(**kwargs: object) -> FakeLockdown:
        calls.append(kwargs)
        return FakeLockdown()

    monkeypatch.setattr(usbmux_module, "list_devices", fake_list_devices)
    monkeypatch.setattr(lockdown_module, "create_using_usbmux", fake_create_using_usbmux)

    result = asyncio.run(detect_normal_mode_devices(request_pairing=True))

    assert result.devices[0].product_type == "iPhone14,2"
    assert calls[0]["autopair"] is True
    assert calls[0]["pair_timeout"] == 90

def test_mdm_protected_pairing_error_is_reported_without_claiming_activation_lock(
    monkeypatch,
) -> None:
    import pymobiledevice3.lockdown as lockdown_module
    import pymobiledevice3.usbmux as usbmux_module

    class MCProtectedError(Exception):
        pass

    async def fake_list_devices() -> list[object]:
        return [SimpleNamespace(serial="TEST-UDID", is_usb=True, connection_type="USB")]

    async def fake_create_using_usbmux(**_kwargs: object) -> FakeLockdown:
        raise MCProtectedError("pairing blocked by mobile configuration")

    monkeypatch.setattr(usbmux_module, "list_devices", fake_list_devices)
    monkeypatch.setattr(lockdown_module, "create_using_usbmux", fake_create_using_usbmux)

    result = asyncio.run(detect_normal_mode_devices(request_pairing=True))

    warning_text = " ".join(result.warnings + result.devices[0].warnings)
    assert "MDM" in warning_text
    assert "قفل فعال‌سازی دستگاه را تعیین کرد" not in warning_text
    assert "نمی‌توان وضعیت قفل فعال‌سازی دستگاه را تعیین کرد" in warning_text
    assert "MCProtectedError" in warning_text
