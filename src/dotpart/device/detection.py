from __future__ import annotations

import asyncio
from dataclasses import dataclass

from dotpart.core.models import DetectedDevice
from dotpart.device.normalizer import normalize_lockdown_values
from dotpart.device.recovery import detect_recovery_mode_devices


@dataclass(slots=True)
class DetectionResult:
    devices: list[DetectedDevice]
    transport_available: bool
    message: str
    warnings: list[str]
    recovery_backend_available: bool = False


class DeviceDetectionError(RuntimeError):
    pass


async def detect_normal_mode_devices(timeout_seconds: float = 8.0) -> DetectionResult:
    """Discover USB devices through Apple usbmux and read Lockdown values.

    Pairing is explicitly disabled. This avoids creating a pairing record or
    prompting the phone to trust the workstation, which is important for boards
    left at the Activation Lock / Setup Assistant screen.
    """
    try:
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.usbmux import list_devices
    except ImportError as exc:
        raise DeviceDetectionError(
            "پکیج pymobiledevice3 همراه برنامه بارگذاری نشده است. نصب برنامه ناقص است."
        ) from exc

    try:
        mux_devices = await asyncio.wait_for(list_devices(), timeout=timeout_seconds)
    except TimeoutError:
        return DetectionResult([], False, "مهلت اتصال به سرویس Apple Mobile Device تمام شد.", [])
    except Exception as exc:  # noqa: BLE001 - third-party transport boundary
        return DetectionResult(
            [],
            False,
            f"سرویس USB اپل در دسترس نیست: {type(exc).__name__}.",
            ["وضعیت Apple Mobile Device Service و کابل USB را بررسی کنید."],
        )

    usb_devices = [
        item for item in mux_devices
        if bool(getattr(item, "is_usb", getattr(item, "connection_type", "USB") == "USB"))
    ]
    results: list[DetectedDevice] = []
    warnings: list[str] = []

    for mux_device in usb_devices:
        serial = getattr(mux_device, "serial", None)
        connection_type = getattr(mux_device, "connection_type", "USB")
        if not serial:
            warnings.append("usbmux یک دستگاه USB بدون شناسه UDID گزارش کرد.")
            continue

        try:
            async def read_device(
                device_serial: str = serial,
                device_connection_type: str = connection_type,
            ) -> DetectedDevice:
                async with await create_using_usbmux(
                    serial=device_serial,
                    connection_type=device_connection_type,
                    autopair=False,
                    pair_timeout=0,
                ) as lockdown:
                    return normalize_lockdown_values(
                        dict(lockdown.all_values),
                        udid=device_serial,
                    )

            device = await asyncio.wait_for(read_device(), timeout=timeout_seconds)
            device.transport = f"usbmux/lockdown ({connection_type})"
            results.append(device)
        except TimeoutError:
            results.append(
                DetectedDevice(
                    transport="usbmux/lockdown",
                    udid=serial,
                    connection_mode="Normal",
                    warnings=["دستگاه در USB شناسایی شد، اما پاسخ Lockdown در زمان مقرر دریافت نشد."],
                )
            )
        except Exception as exc:  # noqa: BLE001 - preserve partial USB discovery on Lockdown failures
            results.append(
                DetectedDevice(
                    transport="usbmux/lockdown",
                    udid=serial,
                    connection_mode="Normal",
                    warnings=[
                        "دستگاه در USB شناسایی شد، اما اطلاعات Lockdown قابل خواندن نبود.",
                        f"جزئیات فنی: {type(exc).__name__}؛ شناسه‌ها در گزارش پنهان می‌مانند.",
                    ],
                )
            )

    if not usb_devices:
        message = "سرویس اپل آماده است؛ دستگاهی از طریق USB در حالت عادی دیده نشد."
    elif results and all(not item.product_type for item in results):
        message = f"{len(results)} دستگاه USB دیده شد؛ اطلاعات کامل Lockdown در دسترس نیست."
        warnings.append(
            "برای برد Activation Lock، محدودیت دسترسی Lockdown ممکن است مانع خواندن بعضی فیلدها شود."
        )
    else:
        message = f"{len(results)} دستگاه USB در حالت عادی شناسایی شد."

    return DetectionResult(results, True, message, warnings)


async def detect_all_devices(timeout_seconds: float = 8.0) -> DetectionResult:
    """Combine non-pairing usbmux discovery with read-only Recovery/DFU scanning."""
    normal = await detect_normal_mode_devices(timeout_seconds=timeout_seconds)
    recovery = await asyncio.to_thread(detect_recovery_mode_devices)

    devices = list(normal.devices)
    existing_ecids = {item.ecid for item in devices if item.ecid}
    for item in recovery.devices:
        if item.ecid and item.ecid in existing_ecids:
            continue
        devices.append(item)
        if item.ecid:
            existing_ecids.add(item.ecid)

    warnings = [*normal.warnings, *recovery.warnings]
    if recovery.devices and normal.devices:
        message = f"{len(devices)} دستگاه در حالت عادی و Recovery/DFU شناسایی شد."
    elif recovery.devices:
        message = f"{len(recovery.devices)} دستگاه در حالت Recovery/DFU شناسایی شد."
    else:
        message = normal.message

    return DetectionResult(
        devices=devices,
        transport_available=normal.transport_available or recovery.backend_available,
        message=message,
        warnings=warnings,
        recovery_backend_available=recovery.backend_available,
    )


def detect_normal_mode_devices_sync(timeout_seconds: float = 8.0) -> DetectionResult:
    """Synchronous adapter for command-line callers without a running event loop."""
    return asyncio.run(detect_normal_mode_devices(timeout_seconds=timeout_seconds))
