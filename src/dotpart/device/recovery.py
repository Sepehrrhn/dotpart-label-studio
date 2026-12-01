from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from dotpart.core.models import DetectedDevice

APPLE_VENDOR_ID = 0x05AC
RECOVERY_PRODUCT_IDS = frozenset({0x1280, 0x1281, 0x1282, 0x1283})
DFU_PRODUCT_ID = 0x1227
WTF_PRODUCT_ID = 0x1222


def classify_apple_product_id(product_id: int) -> str | None:
    """Classify Apple's documented iBoot/DFU USB product IDs."""
    if product_id in RECOVERY_PRODUCT_IDS:
        return "Recovery"
    if product_id == DFU_PRODUCT_ID:
        return "DFU"
    if product_id == WTF_PRODUCT_ID:
        return "WTF"
    return None


@dataclass(slots=True)
class RecoveryScanResult:
    devices: list[DetectedDevice]
    backend_available: bool
    warnings: list[str]


def parse_irecv_serial_descriptor(serial_descriptor: str | None) -> dict[str, str]:
    """Parse the read-only serial descriptor exposed by Apple's iBoot/DFU USB device."""
    if not serial_descriptor:
        return {}

    values: dict[str, str] = {}
    for token in serial_descriptor.split():
        if ":" not in token:
            continue
        key, value = token.split(":", 1)
        key = key.strip().upper()
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            value = value[1:-1]
        if key and value:
            values[key] = value
    return values


def _parse_hex(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value, 16)
    except ValueError:
        return None


def normalize_irecv_values(
    values: Mapping[str, str],
    *,
    connection_mode: str,
    device_profiles: Sequence[Any] = (),
) -> DetectedDevice:
    """Create a partial device snapshot from Recovery/DFU USB descriptors.

    IMEI, sales region and storage capacity are intentionally left empty: the
    iBoot descriptor does not provide those values.
    """
    chip_id = _parse_hex(values.get("CPID"))
    board_id = _parse_hex(values.get("BDID"))
    profile = next(
        (
            item for item in device_profiles
            if chip_id is not None
            and board_id is not None
            and getattr(item, "chip_id", None) == chip_id
            and getattr(item, "board_id", None) == board_id
        ),
        None,
    )

    ecid_value = _parse_hex(values.get("ECID"))
    ecid = str(ecid_value) if ecid_value is not None else None
    product_type = getattr(profile, "product_type", None)
    device_name = getattr(profile, "display_name", None)
    hardware_model = getattr(profile, "hardware_model", None)

    return DetectedDevice(
        transport="libusb/irecv",
        product_type=product_type,
        device_name=device_name,
        ecid=ecid,
        connection_mode=connection_mode,
        hardware_model=hardware_model,
        board_id=f"{board_id:02X}" if board_id is not None else values.get("BDID"),
        chip_id=f"{chip_id:04X}" if chip_id is not None else values.get("CPID"),
        raw_keys_available=sorted(values),
        warnings=[
            "در حالت Recovery/DFU، IMEI، ریجن فروش و ظرفیت حافظه از این رابط USB قابل استخراج نیستند."
        ],
    )


def read_irecv_serial_descriptor(
    usb_device: Any,
    *,
    attempts: int = 2,
    timeout_ms: int = 1000,
) -> tuple[str | None, str | None]:
    """Read iBoot's serial string without requiring USB LANGID enumeration.

    PyUSB's serial_number property first queries string descriptor zero for a
    LANGID. Some Apple Recovery/DFU devices do not expose that descriptor in a
    way PyUSB can enumerate, producing ValueError before the actual iBoot
    string is requested. libirecovery uses a raw GET_DESCRIPTOR request with
    wIndex=0 on Windows; use the same read-only request here.

    Returns (decoded_string, None) on success or (None, error_type) when the
    descriptor cannot be read. No USB interface is claimed and no iBoot
    command or firmware operation is sent.
    """
    try:
        descriptor_index = int(getattr(usb_device, "iSerialNumber", 0) or 0)
    except (TypeError, ValueError):
        return None, "InvalidSerialDescriptorIndex"

    if descriptor_index <= 0:
        return None, "NoSerialDescriptor"

    control_transfer = getattr(usb_device, "ctrl_transfer", None)
    if not callable(control_transfer):
        return None, "ControlTransferUnavailable"

    last_error = "DescriptorUnavailable"
    for _attempt in range(max(1, attempts)):
        try:
            response = bytes(
                control_transfer(
                    0x80,
                    0x06,
                    (0x03 << 8) | descriptor_index,
                    0,
                    255,
                    timeout=timeout_ms,
                )
            )
        except Exception as exc:  # noqa: BLE001 - individual USB descriptor may be unavailable
            last_error = type(exc).__name__
            continue

        if len(response) < 2:
            last_error = "ShortDescriptor"
            continue

        descriptor_length = response[0]
        if (
            response[1] != 0x03
            or descriptor_length < 2
            or descriptor_length > len(response)
            or descriptor_length % 2 != 0
        ):
            last_error = "InvalidStringDescriptor"
            continue

        decoded = "".join(
            chr(response[offset]) if response[offset + 1] == 0 else "?"
            for offset in range(2, descriptor_length, 2)
        ).rstrip("\\x00")
        if decoded:
            return decoded, None
        return None, "EmptySerialDescriptor"

    return None, last_error


def detect_recovery_mode_devices() -> RecoveryScanResult:
    """Enumerate Apple Recovery/DFU USB descriptors without issuing device commands.

    This function deliberately does not instantiate pymobiledevice3.IRecv: that
    class configures USB interfaces as part of initialization. Here we only read
    USB descriptors, so the scan does not send iBoot commands or alter firmware.
    """
    try:
        import libusb_package
        from pymobiledevice3.irecv_devices import IRECV_DEVICES
    except ImportError:
        return RecoveryScanResult(
            [], False, ["ماژول شناسایی Recovery/DFU یا کتابخانه libusb در دسترس نیست."]
        )

    try:
        backend = libusb_package.get_libusb1_backend()
    except (OSError, RuntimeError):
        backend = None

    if backend is None:
        return RecoveryScanResult(
            [],
            False,
            ["کتابخانه libusb بارگذاری نشد؛ شناسایی Recovery/DFU در این سیستم فعال نیست."],
        )

    try:
        from usb.core import find

        usb_devices = list(find(find_all=True, idVendor=APPLE_VENDOR_ID, backend=backend) or [])
    except Exception as exc:  # noqa: BLE001 - isolate optional USB backend failures
        return RecoveryScanResult(
            [],
            False,
            [f"اسکن سطح پایین USB در دسترس نیست: {type(exc).__name__}."],
        )

    detected: list[DetectedDevice] = []
    warnings: list[str] = []
    for usb_device in usb_devices:
        product_id = int(getattr(usb_device, "idProduct", 0))
        connection_mode = classify_apple_product_id(product_id)
        if connection_mode is None:
            continue

        descriptor, descriptor_error = read_irecv_serial_descriptor(usb_device)
        if descriptor_error:
            warnings.append(
                f"دستگاه {connection_mode} شناسایی شد، اما Serial Descriptor خوانده نشد "
                f"({descriptor_error}). تشخیص حالت اتصال همچنان معتبر است."
            )

        values = parse_irecv_serial_descriptor(descriptor)
        detected.append(
            normalize_irecv_values(
                values,
                connection_mode=connection_mode,
                device_profiles=IRECV_DEVICES,
            )
        )

    if usb_devices and not detected:
        warnings.append("دستگاه USB اپل دیده شد، اما شناسه Recovery/DFU قابل تشخیص نبود.")
    return RecoveryScanResult(detected, True, warnings)
