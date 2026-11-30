from __future__ import annotations

import ctypes
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from ctypes import wintypes
from dataclasses import dataclass

from dotpart.setup.prerequisites import (
    apple_mobile_device_service_state,
    is_windows,
    winget_available,
)


@dataclass(slots=True)
class InstallOutcome:
    success: bool
    message: str
    reboot_required: bool = False


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", wintypes.ULONG),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HANDLE),
        ("dwHotKey", wintypes.DWORD),
        ("hIconOrMonitor", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def _run_elevated(
    arguments: list[str], *, timeout_seconds: int
) -> tuple[bool, int | None, str]:
    """Run one fixed Windows prerequisite command through the standard UAC consent UI."""
    if not is_windows():
        return False, None, "عملیات ارتقای دسترسی فقط در ویندوز پشتیبانی می‌شود."
    if not arguments:
        return False, None, "فرمان نصب خالی است."

    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(_ShellExecuteInfo)
    info.fMask = 0x00000040  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = arguments[0]
    info.lpParameters = subprocess.list2cmdline(arguments[1:])
    info.nShow = 0  # SW_HIDE

    kernel32 = None
    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_ShellExecuteInfo)]
        shell32.ShellExecuteExW.restype = wintypes.BOOL
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        started = bool(shell32.ShellExecuteExW(ctypes.byref(info)))
        if not started:
            error_code = int(ctypes.get_last_error())
            if error_code == 1223:
                return False, None, "درخواست دسترسی Administrator در پنجره UAC لغو شد."
            return False, None, f"Windows نتوانست عملیات را با دسترسی Administrator اجرا کند (کد {error_code})."

        wait_result = int(
            kernel32.WaitForSingleObject(
                info.hProcess, timeout_seconds * 1000
            )
        )
        if wait_result == 0x00000102:  # WAIT_TIMEOUT
            return False, None, "عملیات نصب بیش از زمان مجاز طول کشید."
        if wait_result != 0:
            return False, None, "نظارت بر فرایند نصب ویندوز ناموفق بود."

        exit_code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(exit_code)):
            return False, None, "دریافت نتیجه فرایند نصب ممکن نشد."
        return True, int(exit_code.value), ""
    except (AttributeError, OSError) as exc:
        return False, None, f"اجرای عملیات UAC ناموفق بود: {type(exc).__name__}."
    finally:
        if info.hProcess and kernel32 is not None:
            kernel32.CloseHandle(info.hProcess)


class PrerequisiteInstaller:
    """Installs host prerequisites without asking the user to run shell commands.

    The main application and Python dependencies are bundled with the app. The
    only host-level dependency installed by this bootstrapper in v0.1 is Apple's
    usbmux service. Recovery/DFU kernel-driver binding is intentionally not
    mutated until the correct Apple device interface can be tested and a safe
    rollback path is implemented. Windows displays its standard UAC consent
    dialog only when an administrator-level action is required.
    """

    APPLE_WINGET_ID = "Apple.AppleMobileDeviceSupport"
    APPLE_CLASSIC_ITUNES_URL = "https://www.apple.com/itunes/download/win64"

    def install_apple_mobile_device_support(self) -> InstallOutcome:
        if not is_windows():
            return InstallOutcome(False, "نصب سرویس اپل فقط در ویندوز پشتیبانی می‌شود.")

        state = apple_mobile_device_service_state()
        if state == "running":
            return InstallOutcome(True, "سرویس اپل از قبل نصب و فعال است.")
        if state == "stopped":
            started, exit_code, error = _run_elevated(
                ["sc.exe", "start", "Apple Mobile Device Service"],
                timeout_seconds=30,
            )
            if started and exit_code in (0, 1056):
                if apple_mobile_device_service_state() == "running":
                    return InstallOutcome(True, "سرویس Apple Mobile Device فعال شد.")
            if error and "لغو شد" in error:
                return InstallOutcome(False, error)

        if winget_available():
            verified, verify_message = self._verify_winget_package_publisher()
            if verified:
                outcome = self._install_with_winget()
                if outcome.success:
                    return outcome
                winget_error = outcome.message
            else:
                winget_error = verify_message
        else:
            winget_error = "winget روی این ویندوز در دسترس نیست."

        fallback = self._install_from_apple_classic_installer()
        if fallback.success:
            return fallback
        return InstallOutcome(
            False,
            f"نصب خودکار سرویس اپل موفق نشد.\nمسیر winget: {winget_error}\nمسیر رسمی Apple: {fallback.message}",
            fallback.reboot_required,
        )

    def _verify_winget_package_publisher(self) -> tuple[bool, str]:
        command = [
            "winget.exe",
            "show",
            "--exact",
            "--id",
            self.APPLE_WINGET_ID,
            "--source",
            "winget",
            "--accept-source-agreements",
        ]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"بررسی مشخصات بسته winget ناموفق بود: {exc}"
        output = f"{result.stdout}\n{result.stderr}"
        normalized = output.lower().replace(" ", "")
        if result.returncode != 0:
            return False, "بسته Apple Mobile Device Support در منبع winget قابل بررسی نبود."
        if "publisher:appleinc." not in normalized and "publisher:appleinc" not in normalized:
            return False, "ناشر بسته winget به‌صورت Apple Inc. تأیید نشد؛ نصب متوقف شد."
        return True, "ناشر بسته Apple Inc. تأیید شد."

    def _install_with_winget(self) -> InstallOutcome:
        command = [
            "winget.exe",
            "install",
            "--exact",
            "--id",
            self.APPLE_WINGET_ID,
            "--source",
            "winget",
            "--silent",
            "--accept-package-agreements",
            "--accept-source-agreements",
            "--disable-interactivity",
        ]
        started, returncode, error = _run_elevated(command, timeout_seconds=900)
        if not started or returncode is None:
            return InstallOutcome(False, error)
        if returncode not in (0, 3010, 1641):
            return InstallOutcome(
                False,
                f"winget نتوانست سرویس اپل را نصب کند (کد خروج {returncode}).",
            )
        return self._verify_and_start_service(returncode in (3010, 1641))

    def _install_from_apple_classic_installer(self) -> InstallOutcome:
        if not is_windows():
            return InstallOutcome(False, "این مسیر فقط در ویندوز قابل اجراست.")

        destination_dir = os.path.join(tempfile.gettempdir(), "DotpartSetup")
        os.makedirs(destination_dir, exist_ok=True)
        installer_path = os.path.join(destination_dir, "iTunes64Setup.exe")
        request = urllib.request.Request(
            self.APPLE_CLASSIC_ITUNES_URL,
            headers={"User-Agent": "DotpartLabelStudioSetup/0.1"},
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response, open(
                installer_path, "wb"
            ) as target:
                final_url = response.geturl().lower()
                content_type = response.headers.get("Content-Type", "").lower()
                if "apple.com" not in final_url or "text/html" in content_type:
                    return InstallOutcome(
                        False,
                        "Apple صفحه دانلود را به فایل نصب مستقیم تبدیل نکرد؛ فایل اجرا نشد.",
                    )
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
        except (OSError, TimeoutError, urllib.error.URLError, ValueError) as exc:
            return InstallOutcome(
                False, f"دریافت نصب‌کننده کلاسیک از Apple ناموفق بود: {exc}"
            )

        if not self._has_valid_apple_signature(installer_path):
            try:
                os.remove(installer_path)
            except OSError:
                pass
            return InstallOutcome(
                False,
                "امضای دیجیتال فایل دانلودشده به Apple Inc. تعلق ندارد یا معتبر نیست؛ فایل اجرا نشد.",
            )

        started, returncode, error = _run_elevated(
            [installer_path, "/quiet", "/norestart"], timeout_seconds=1200
        )
        if not started or returncode is None:
            return InstallOutcome(False, error)
        if returncode not in (0, 3010, 1641):
            return InstallOutcome(
                False, f"نصب‌کننده Apple خطا داد (کد خروج {returncode})."
            )
        return self._verify_and_start_service(returncode in (3010, 1641))

    @staticmethod
    def _has_valid_apple_signature(path: str) -> bool:
        escaped = path.replace("'", "''")
        script = (
            f"$s=Get-AuthenticodeSignature -LiteralPath '{escaped}'; "
            "if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'Apple Inc') "
            "{ exit 0 } else { exit 1 }"
        )
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    @staticmethod
    def _verify_and_start_service(reboot_required: bool) -> InstallOutcome:
        state = apple_mobile_device_service_state()
        if state == "running":
            return InstallOutcome(
                True, "Apple Mobile Device Support نصب شد و سرویس فعال است.", reboot_required
            )
        if state in {"stopped", "missing"}:
            started, exit_code, error = _run_elevated(
                ["sc.exe", "start", "Apple Mobile Device Service"],
                timeout_seconds=30,
            )
            if started and exit_code in (0, 1056):
                if apple_mobile_device_service_state() == "running":
                    return InstallOutcome(
                        True, "Apple Mobile Device Service با موفقیت فعال شد.", reboot_required
                    )
            if error:
                return InstallOutcome(False, error, reboot_required)

        return InstallOutcome(
            False,
            "نصب‌کننده تمام شد اما سرویس Apple Mobile Device شناسایی نشد؛ ممکن است راه‌اندازی مجدد ویندوز لازم باشد.",
            reboot_required,
        )
