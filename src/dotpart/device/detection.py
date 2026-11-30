from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from dotpart.core.models import DetectedDevice
from dotpart.device.normalizer import normalize_lockdown_values


@dataclass(slots=True)
class DetectionResult:
    devices: list[DetectedDevice]
    transport_available: bool
    message: str
    warnings: list[str]


class DeviceDetectionError(RuntimeError):
    pass


async def detect_normal_mode_devices(timeout_seconds: float = 8.0) -> DetectionResult:
    """Discover devices through Apple's usbmux service and query Lockdown.

    This is read-only. It does not activate, restore, pair, jailbreak, or bypass
    Activation Lock. If Lockdown refuses access, the hardware can still appear in
    usbmux and is returned with a warning and partial data.
    """
    # Make the libusb DLL shipped by libusb-package discoverable to native
    # Windows loading APIs before pymobiledevice3 loads its Recovery/DFU layer.
    try:
        import os
        import libusb_package

        bundled_libusb = libusb_package.get_library_path()
        if bundled_libusb is not None and hasattr(os, "add_dll_directory"):
            # Keep the DLL directory handle alive for the lifetime of the process.
            _ = os.add_dll_directory(str(bundled_libusb.parent))
    except (ImportError, OSError):
        pass

    try:
        from pymobiledevice3.usbmux import list_devices
        from pymobiledevice3.lockdown import create_using_usbmux
    except ImportError as exc:
        raise DeviceDetectionError(
            "پکیج pymobiledevice3 همراه برنامه بارگذاری نشده است. نصب برنامه ناقص است."
        ) from exc

    try:
        mux_devices = await asyncio.wait_for(list_devices(), timeout=timeout_seconds)
    except asyncio.TimeoutError:
        return DetectionResult([], False, "مهلت اتصال به سرویس Apple Mobile Device تمام شد.", [])
    except Exception as exc:  # third-party transport errors are surfaced to the UI
        return DetectionResult(
            [], False, f"سرویس USB اپل در دسترس نیست: {type(exc).__name__}", [str(exc)]
        )

    results: list[DetectedDevice] = []
    warnings: list[str] = []
    for mux_device in mux_devices:
        serial = getattr(mux_device, "serial", None)
        connection_type = getattr(mux_device, "connection_type", "USB")
        is_usb = bool(getattr(mux_device, "is_usb", True))
        if not is_usb:
            continue

        try:
            async def read_device() -> DetectedDevice:
                async with await create_using_usbmux(serial=serial) as lockdown:
                    values: dict[str, Any] = dict(lockdown.all_values)
                    return normalize_lockdown_values(values, udid=serial)

            device = await asyncio.wait_for(read_device(), timeout=timeout_seconds)
            device.transport = f"usbmux/lockdown ({connection_type})"
            results.append(device)
        except asyncio.TimeoutError:
            results.append(
                DetectedDevice(
                    transport="usbmux/lockdown",
                    udid=serial,
                    warnings=["دستگاه در USB شناسایی شد، اما پاسخ Lockdown در زمان مقرر دریافت نشد."],
                )
            )
        except Exception as exc:
            results.append(
                DetectedDevice(
                    transport="usbmux/lockdown",
                    udid=serial,
                    warnings=[
                        "دستگاه در USB شناسایی شد، اما دسترسی به اطلاعات Lockdown ممکن نشد.",
                        f"جزئیات فنی: {type(exc).__name__} (شناسه‌ها در گزارش پنهان می‌مانند).",
                    ],
                )
            )

    if not mux_devices:
        return DetectionResult([], True, "سرویس اپل آماده است؛ دستگاهی از طریق USB دیده نشد.", [])
    if results and all(not d.product_type for d in results):
        warnings.append(
            "USB دستگاه را دیده است، اما برای خواندن مشخصات کامل باید مسیر Recovery/DFU یا محدودیت Pairing بررسی شود."
        )
    return DetectionResult(results, True, f"{len(results)} دستگاه USB شناسایی شد.", warnings)


def detect_normal_mode_devices_sync(timeout_seconds: float = 8.0) -> DetectionResult:
    return asyncio.run(detect_normal_mode_devices(timeout_seconds=timeout_seconds))
