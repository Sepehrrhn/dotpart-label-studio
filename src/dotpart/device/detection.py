from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from dotpart.core.models import DetectedDevice
from dotpart.device.normalizer import normalize_lockdown_values
from dotpart.device.recovery import (
    APPLE_VENDOR_ID,
    classify_apple_product_id,
    detect_recovery_mode_devices,
)

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class DetectionResult:
    devices: list[DetectedDevice]
    transport_available: bool
    message: str
    warnings: list[str]
    recovery_backend_available: bool = False


class DeviceDetectionError(RuntimeError):
    pass


async def detect_normal_mode_devices(
    timeout_seconds: float = 8.0,
    *,
    request_pairing: bool = False,
) -> DetectionResult:
    """Discover USB devices through Apple usbmux and read Lockdown values.

    Pairing is disabled during automatic scans. A separate, explicit user action
    may request pairing so the phone can display its Trust dialog. Only that path
    creates a local pairing record, after the user approves on the device.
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
                    autopair=request_pairing,
                    pair_timeout=90 if request_pairing else 0,
                ) as lockdown:
                    return normalize_lockdown_values(
                        dict(lockdown.all_values),
                        udid=device_serial,
                    )

            operation_timeout = timeout_seconds + 105 if request_pairing else timeout_seconds
            device = await asyncio.wait_for(read_device(), timeout=operation_timeout)
            device.transport = f"usbmux/lockdown ({connection_type})"
            results.append(device)
        except TimeoutError:
            timeout_warning = (
                "مهلت انتظار برای Trust تمام شد؛ قفل آیفون را باز کنید، پیام اعتماد را تأیید کنید و دوباره تلاش کنید."
                if request_pairing
                else "دستگاه در USB شناسایی شد، اما پاسخ Lockdown در زمان مقرر دریافت نشد."
            )
            results.append(
                DetectedDevice(
                    transport="usbmux/lockdown",
                    udid=serial,
                    connection_mode="Normal",
                    warnings=[timeout_warning],
                )
            )
        except Exception as exc:  # noqa: BLE001 - preserve partial USB discovery on Lockdown failures
            results.append(
                DetectedDevice(
                    transport="usbmux/lockdown",
                    udid=serial,
                    connection_mode="Normal",
                    warnings=[
                        (
                            "درخواست اعتماد کامل نشد؛ گوشی را باز کنید و در صورت نمایش پیام، Trust را بزنید."
                            if request_pairing
                            else "دستگاه در USB شناسایی شد، اما اطلاعات Lockdown قابل خواندن نبود."
                        ),
                        f"جزئیات فنی: {type(exc).__name__}؛ شناسه‌ها در گزارش پنهان می‌مانند.",
                    ],
                )
            )

    if not usb_devices:
        message = "سرویس اپل آماده است؛ دستگاهی از طریق USB در حالت عادی دیده نشد."
    elif results and all(not item.product_type for item in results):
        message = f"{len(results)} دستگاه USB دیده شد؛ اطلاعات کامل Lockdown در دسترس نیست."
        warnings.append(
            (
                "درخواست Trust موفق نشد یا دستگاه در وضعیت Setup Assistant/Activation Lock است؛ "
                "محدودیت دسترسی Lockdown ممکن است مانع خواندن فیلدها شود."
                if request_pairing
                else "برای برد Activation Lock، محدودیت دسترسی Lockdown ممکن است مانع خواندن بعضی فیلدها شود."
            )
        )
    elif request_pairing:
        message = "اتصال مورداعتماد برقرار شد؛ اطلاعاتی که Lockdown در این وضعیت ارائه می‌کند خوانده شد."
    else:
        message = f"{len(results)} دستگاه USB در حالت عادی شناسایی شد."

    return DetectionResult(results, True, message, warnings)


async def detect_all_devices(
    timeout_seconds: float = 8.0,
    *,
    request_pairing: bool = False,
) -> DetectionResult:
    """Combine usbmux discovery with read-only Recovery/DFU scanning.

    Pairing is opt-in and is only requested after an explicit user action.
    """
    normal = await detect_normal_mode_devices(
        timeout_seconds=timeout_seconds,
        request_pairing=request_pairing,
    )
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


async def probe_device_presence(timeout_seconds: float = 4.0) -> tuple[tuple[str, ...], ...]:
    """Return a lightweight Apple USB connection signature without reading Lockdown data."""
    signature: set[tuple[str, ...]] = set()
    try:
        from pymobiledevice3.usbmux import list_devices

        devices = await asyncio.wait_for(list_devices(), timeout=timeout_seconds)
        for device in devices:
            connection_type = getattr(device, "connection_type", "USB")
            connection_name = str(
                getattr(connection_type, "name", connection_type)
            ).upper()
            is_usb_value = getattr(device, "is_usb", None)
            if callable(is_usb_value):
                is_usb_value = is_usb_value()
            is_usb = (
                bool(is_usb_value)
                if is_usb_value is not None
                else "USB" in connection_name
            )
            serial = getattr(device, "serial", None) or getattr(
                device, "serial_number", None
            )
            if is_usb and serial:
                signature.add(
                    (
                        "normal",
                        connection_name,
                        str(serial),
                    )
                )
    except Exception as exc:  # noqa: BLE001 - absence of usbmux must not disable DFU probing
        LOGGER.debug("usbmux presence probe failed: %s", type(exc).__name__)

    try:
        import libusb_package
        from usb.core import find

        backend = libusb_package.get_libusb1_backend()
        if backend is not None:
            usb_devices = find(
                find_all=True,
                idVendor=APPLE_VENDOR_ID,
                backend=backend,
            ) or []
            for device in usb_devices:
                product_id = int(getattr(device, "idProduct", 0))
                mode = classify_apple_product_id(product_id)
                if mode is None:
                    continue
                try:
                    serial_descriptor = getattr(device, "serial_number", None)
                except Exception:  # noqa: BLE001 - descriptor may require a driver
                    serial_descriptor = None
                signature.add(
                    (
                        "recovery",
                        mode,
                        f"{product_id:04X}",
                        str(serial_descriptor or ""),
                    )
                )
    except Exception as exc:  # noqa: BLE001 - optional libusb/driver availability
        LOGGER.debug("libusb presence probe failed: %s", type(exc).__name__)

    return tuple(sorted(signature))


def detect_normal_mode_devices_sync(timeout_seconds: float = 8.0) -> DetectionResult:
    """Synchronous adapter for command-line callers without a running event loop."""
    return asyncio.run(detect_normal_mode_devices(timeout_seconds=timeout_seconds))
