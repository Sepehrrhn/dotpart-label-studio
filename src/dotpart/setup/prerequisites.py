from __future__ import annotations

import ctypes
import ctypes.util
import importlib.util
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Sequence


class CheckStatus(StrEnum):
    READY = "آماده"
    MISSING = "نیازمند نصب"
    WARNING = "نیازمند بررسی"
    INFO = "اطلاعات"


@dataclass(slots=True)
class PrerequisiteCheck:
    key: str
    title: str
    status: CheckStatus
    detail: str
    can_auto_install: bool = False

    def to_dict(self) -> dict[str, str | bool]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


def is_windows() -> bool:
    return sys.platform == "win32"


def is_admin() -> bool:
    if not is_windows():
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _run(command: Sequence[str], timeout: int = 12) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def apple_mobile_device_service_state() -> str:
    """Return running/stopped/missing/unknown for Apple's Windows usbmux service."""
    if not is_windows():
        return "not-windows"
    result = _run(["sc.exe", "query", "Apple Mobile Device Service"])
    if result is None:
        return "unknown"
    text = f"{result.stdout}\n{result.stderr}".lower()
    if "1060" in text or "does not exist" in text or "not exist as an installed service" in text:
        return "missing"
    if "1062" in text:
        return "stopped"
    if "running" in text or "state              : 4" in text or "state           : 4" in text:
        return "running"
    if result.returncode == 0:
        return "stopped"
    return "unknown"


def check_prerequisites() -> list[PrerequisiteCheck]:
    checks: list[PrerequisiteCheck] = []
    if not is_windows():
        checks.append(
            PrerequisiteCheck(
                "os", "سیستم‌عامل", CheckStatus.MISSING,
                "نسخه عملیاتی این پروژه برای Windows 10/11 نسخه ۶۴ بیتی طراحی شده است.",
            )
        )
        return checks

    arch = platform.machine().lower()
    checks.append(
        PrerequisiteCheck(
            "os", "Windows 10/11 64-bit",
            CheckStatus.READY if arch in {"amd64", "x86_64"} else CheckStatus.WARNING,
            f"Windows شناسایی شد؛ معماری: {platform.machine()}.",
        )
    )

    bundled = importlib.util.find_spec("pymobiledevice3") is not None
    checks.append(
        PrerequisiteCheck(
            "pymobiledevice3", "موتور ارتباط با iPhone",
            CheckStatus.READY if bundled else CheckStatus.MISSING,
            "کتابخانه همراه برنامه است." if bundled else "بسته ارتباطی در محیط اجرا پیدا نشد.",
            False,
        )
    )

    service_state = apple_mobile_device_service_state()
    if service_state == "running":
        service_status, service_detail, can_install = (
            CheckStatus.READY, "Apple Mobile Device Service در حال اجراست.", False
        )
    elif service_state == "stopped":
        service_status, service_detail, can_install = (
            CheckStatus.WARNING, "سرویس اپل نصب است اما متوقف شده؛ برنامه می‌تواند آن را فعال کند.", True
        )
    elif service_state == "missing":
        service_status, service_detail, can_install = (
            CheckStatus.MISSING,
            "سرویس USB اپل نصب نیست؛ نصب خودکار Apple Mobile Device Support لازم است.",
            True,
        )
    else:
        service_status, service_detail, can_install = (
            CheckStatus.WARNING, "وضعیت سرویس اپل قابل تشخیص نبود.", True
        )
    checks.append(
        PrerequisiteCheck(
            "apple_mobile_device_service", "درایور و سرویس USB اپل",
            service_status, service_detail, can_install,
        )
    )

    libusb_ready = importlib.util.find_spec("libusb_package") is not None
    checks.append(
        PrerequisiteCheck(
            "libusb_runtime", "کتابخانه USB سطح پایین",
            CheckStatus.READY if libusb_ready else CheckStatus.MISSING,
            "نسخه قابل بسته‌بندی libusb همراه برنامه است." if libusb_ready else "کتابخانه libusb در محیط اجرا پیدا نشد.",
            False,
        )
    )

    checks.append(
        PrerequisiteCheck(
            "recovery_driver", "درایور Recovery / DFU",
            CheckStatus.WARNING,
            "نیاز به آزمون روی برد واقعی دارد. نصب خودکار WinUSB تا پیش از اطمینان از عدم تداخل با 3uTools غیرفعال است.",
            False,
        )
    )
    checks.append(
        PrerequisiteCheck(
            "data", "ذخیره‌سازی محلی",
            CheckStatus.READY,
            "بانک اطلاعاتی SQLite داخل پوشه داده محلی برنامه ایجاد می‌شود؛ به اینترنت یا سرور نیاز ندارد.",
        )
    )
    return checks


def start_apple_mobile_device_service() -> tuple[bool, str]:
    if not is_windows():
        return False, "این عملیات فقط در ویندوز قابل اجراست."
    result = _run(["sc.exe", "start", "Apple Mobile Device Service"], timeout=20)
    if result is None:
        return False, "اجرای دستور Windows Service Control موفق نبود."
    text = (result.stdout + "\n" + result.stderr).strip()
    state = apple_mobile_device_service_state()
    if state == "running":
        return True, "سرویس Apple Mobile Device با موفقیت فعال شد."
    return False, text or "سرویس اپل فعال نشد."


def winget_available() -> bool:
    return shutil.which("winget.exe") is not None or shutil.which("winget") is not None
