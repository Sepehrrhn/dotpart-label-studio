from __future__ import annotations

import ctypes
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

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

    Python and application dependencies are bundled with the program. If WinGet
    is missing, the official Microsoft App Installer MSIXBundle is bootstrapped
    from aka.ms/getwinget and registered for the current Windows user. Windows
    validates the signed MSIX package during Add-AppxPackage. The Apple package
    is then installed from the WinGet community source after confirming that its
    listed publisher is Apple Inc. Recovery/DFU kernel drivers are never replaced
    automatically in this version.
    """

    APPLE_WINGET_ID = "Apple.AppleMobileDeviceSupport"
    WINGET_BOOTSTRAP_URL = "https://aka.ms/getwinget"
    TRUSTED_WINGET_BOOTSTRAP_HOSTS = frozenset({
        "aka.ms",
        "download.microsoft.com",
        "github.com",
        "release-assets.githubusercontent.com",
    })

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
            if (
                started
                and exit_code in (0, 1056)
                and apple_mobile_device_service_state() == "running"
            ):
                return InstallOutcome(True, "سرویس Apple Mobile Device فعال شد.")
            if error and "لغو شد" in error:
                return InstallOutcome(False, error)

        if not winget_available():
            bootstrap = self._bootstrap_winget()
            if not bootstrap.success:
                return bootstrap

        verified, verify_message = self._verify_winget_package_publisher()
        if not verified:
            return InstallOutcome(
                False,
                f"منبع بسته Apple قابل تأیید نیست؛ نصب متوقف شد. {verify_message}",
            )

        outcome = self._install_with_winget()
        if outcome.success:
            return outcome
        return InstallOutcome(
            False,
            f"نصب Apple Mobile Device Support موفق نشد: {outcome.message}",
            outcome.reboot_required,
        )

    @classmethod
    def _trusted_bootstrap_host(cls, url: str) -> bool:
        parsed = urlparse(url)
        return parsed.scheme == "https" and (parsed.hostname or "").lower() in cls.TRUSTED_WINGET_BOOTSTRAP_HOSTS

    def _bootstrap_winget(self) -> InstallOutcome:
        """Install the official signed Microsoft App Installer package per-user."""
        if not is_windows():
            return InstallOutcome(False, "راه‌اندازی WinGet فقط در ویندوز پشتیبانی می‌شود.")

        destination_dir = Path(tempfile.gettempdir()) / "DotpartSetup"
        destination_dir.mkdir(parents=True, exist_ok=True)
        package_path = destination_dir / "Microsoft.DesktopAppInstaller.msixbundle"
        request = urllib.request.Request(
            self.WINGET_BOOTSTRAP_URL,
            headers={"User-Agent": "DotpartLabelStudioSetup/0.1"},
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                final_url = response.geturl()
                if not self._trusted_bootstrap_host(final_url):
                    return InstallOutcome(
                        False,
                        "نشانی نهایی دریافت App Installer متعلق به منبع مورد تأیید مایکروسافت نیست؛ دانلود متوقف شد.",
                    )
                content_type = response.headers.get("Content-Type", "").lower()
                with package_path.open("wb") as target:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        target.write(chunk)
                if "text/html" in content_type or package_path.stat().st_size < 500_000:
                    package_path.unlink(missing_ok=True)
                    return InstallOutcome(False, "پاسخ دریافت‌شده یک MSIXBundle معتبر به نظر نمی‌رسد.")
        except (OSError, TimeoutError, urllib.error.URLError, ValueError) as exc:
            return InstallOutcome(
                False, f"دریافت App Installer رسمی مایکروسافت ناموفق بود: {type(exc).__name__}."
            )

        try:
            with zipfile.ZipFile(package_path) as archive:
                names = set(archive.namelist())
                if not any(name.lower().endswith("appxbundlemanifest.xml") for name in names):
                    package_path.unlink(missing_ok=True)
                    return InstallOutcome(False, "ساختار MSIXBundle دریافت‌شده معتبر نیست.")
                if archive.testzip() is not None:
                    package_path.unlink(missing_ok=True)
                    return InstallOutcome(False, "اعتبارسنجی ساختار آرشیو App Installer ناموفق بود.")
        except (OSError, zipfile.BadZipFile):
            package_path.unlink(missing_ok=True)
            return InstallOutcome(False, "فایل App Installer دانلودشده خراب یا ناقص است.")

        escaped_path = str(package_path).replace("'", "''")
        command = (
            "$ErrorActionPreference='Stop'; "
            f"Add-AppxPackage -Path '{escaped_path}'; "
            "exit 0"
        )
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                capture_output=True,
                text=True,
                timeout=600,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return InstallOutcome(False, f"ثبت App Installer در ویندوز ناموفق بود: {type(exc).__name__}.")
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            return InstallOutcome(
                False,
                "ویندوز نتوانست App Installer را ثبت کند؛ ممکن است پیش‌نیازهای MSIX در این ویندوز موجود نباشند. "
                + detail[-900:],
            )

        local_windows_apps = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WindowsApps"
        if local_windows_apps.is_dir():
            os.environ["PATH"] = str(local_windows_apps) + os.pathsep + os.environ.get("PATH", "")

        if not winget_available():
            return InstallOutcome(
                False,
                "App Installer نصب شد، اما فرمان WinGet هنوز در این نشست ویندوز در دسترس نیست؛ "
                "یک بار برنامه را ببندید و دوباره اجرا کنید.",
            )
        return InstallOutcome(True, "App Installer رسمی مایکروسافت نصب و WinGet آماده شد.")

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
            return False, "ناشر بسته winget به‌صورت Apple Inc. تأیید نشد."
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
            if (
                started
                and exit_code in (0, 1056)
                and apple_mobile_device_service_state() == "running"
            ):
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
