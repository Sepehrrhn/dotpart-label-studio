from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from dotpart import __version__

APP_ID = "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}"
APP_NAME = "Dotpart Label Studio"
UPDATE_MANIFEST_URL = (
    "https://github.com/Sepehrrhn/dotpart-label-studio/"
    "releases/latest/download/stable.json"
)
MAX_MANIFEST_BYTES = 512 * 1024
MAX_INSTALLER_BYTES = 250 * 1024 * 1024
_REPOSITORY_PATH = "Sepehrrhn/dotpart-label-studio"
_RELEASE_ASSET_HOSTS = frozenset(
    {"release-assets.githubusercontent.com", "objects.githubusercontent.com"}
)
_VERSION_PATTERN = re.compile(r"^\d+(?:\.\d+){1,3}$")
_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
_INSTALLER_PATTERN = re.compile(r"^DotpartLabelStudio-Setup-[0-9.]+-x64\.exe$")
_RELEASE_VERSION_PATTERN = r"\d+(?:\.\d+){1,3}"
_RELEASE_INSTALLER_PATTERN = r"DotpartLabelStudio-Setup-[0-9.]+-x64\.exe"
_LATEST_MANIFEST_PATH = (
    f"/{_REPOSITORY_PATH}/releases/latest/download/stable.json"
)


class UpdateError(RuntimeError):
    """Raised when an update manifest or installer cannot be trusted or applied."""


@dataclass(frozen=True)
class UpdateInfo:
    current_version: str
    version: str
    release_notes: str
    published_at: str
    installer_url: str
    installer_sha256: str
    installer_size: int
    installer_filename: str


ProgressCallback = Callable[[int, int], None]


def _version_key(value: str) -> tuple[int, int, int, int]:
    if not isinstance(value, str) or not _VERSION_PATTERN.fullmatch(value):
        raise UpdateError(f"نسخه نامعتبر در اطلاعات به‌روزرسانی: {value!r}")
    parts = [int(part) for part in value.split(".")]
    padded = parts + [0] * (4 - len(parts))
    return padded[0], padded[1], padded[2], padded[3]


def _validate_update_url(url: str, *, allow_release_asset_hosts: bool = False) -> None:
    try:
        parts = urlsplit(url)
        hostname = (parts.hostname or "").lower()
        port = parts.port
    except ValueError as exc:
        raise UpdateError("نشانی دریافت به‌روزرسانی معتبر نیست.") from exc

    if (
        parts.scheme != "https"
        or port not in (None, 443)
        or parts.username is not None
        or parts.password is not None
    ):
        raise UpdateError("منبع به‌روزرسانی باید HTTPS و بدون اطلاعات ورود باشد.")

    if hostname in _RELEASE_ASSET_HOSTS:
        if allow_release_asset_hosts:
            return
        raise UpdateError("میزبان فایل فقط پس از تغییرمسیر معتبر GitHub قابل‌قبول است.")

    if hostname != "github.com":
        raise UpdateError("منبع به‌روزرسانی باید GitHub Releases باشد.")

    path = unquote(parts.path)
    allowed_path = path == _LATEST_MANIFEST_PATH
    allowed_path = allowed_path or bool(
        re.fullmatch(
            rf"/{re.escape(_REPOSITORY_PATH)}/releases/download/"
            rf"v{_RELEASE_VERSION_PATTERN}/stable\.json",
            path,
        )
    )
    allowed_path = allowed_path or bool(
        re.fullmatch(
            rf"/{re.escape(_REPOSITORY_PATH)}/releases/download/"
            rf"v{_RELEASE_VERSION_PATTERN}/{_RELEASE_INSTALLER_PATTERN}",
            path,
        )
    )
    if not allowed_path or parts.query or parts.fragment:
        raise UpdateError("مسیر URL خارج از فایل‌های مجاز GitHub Releases است.")


class _SafeRedirectHandler(HTTPRedirectHandler):
    """Validate every redirect target before urllib follows it."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirect_url = urljoin(req.full_url, newurl)
        _validate_update_url(redirect_url, allow_release_asset_hosts=True)
        return super().redirect_request(
            req, fp, code, msg, headers, redirect_url
        )


def _open_response(request: Request, *, timeout: int):
    opener = build_opener(_SafeRedirectHandler())
    return opener.open(request, timeout=timeout)


def _open_https(url: str, *, timeout: int):
    _validate_update_url(url)
    request = Request(
        url,
        headers={
            "User-Agent": f"DotpartLabelStudio/{__version__}",
            "Accept": "application/json, application/octet-stream, */*",
        },
    )
    response = _open_response(request, timeout=timeout)
    try:
        _validate_update_url(
            response.geturl(), allow_release_asset_hosts=True
        )
    except Exception:
        response.close()
        raise
    return response


def check_for_update(
    current_version: str | None = None,
    manifest_url: str = UPDATE_MANIFEST_URL,
) -> UpdateInfo | None:
    """Fetch and validate the public stable GitHub Release feed."""
    installed_version = current_version or __version__
    installed_key = _version_key(installed_version)

    _validate_update_url(manifest_url)
    if manifest_url != UPDATE_MANIFEST_URL:
        raise UpdateError("نشانی فید باید دقیقاً از مسیر پایدار GitHub Releases باشد.")

    with _open_https(manifest_url, timeout=12) as response:
        payload = response.read(MAX_MANIFEST_BYTES + 1)
    if len(payload) > MAX_MANIFEST_BYTES:
        raise UpdateError("فایل اطلاعات نسخه بیش از اندازه بزرگ است.")

    try:
        manifest = json.loads(payload.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateError("فایل اطلاعات نسخه معتبر نیست.") from exc
    if not isinstance(manifest, dict):
        raise UpdateError("ساختار اطلاعات نسخه معتبر نیست.")

    if (
        manifest.get("schema_version") != 1
        or manifest.get("app_id") != APP_ID
        or manifest.get("app_name") != APP_NAME
        or manifest.get("channel") != "stable"
    ):
        raise UpdateError("این فایل، فید معتبر نسخه پایدار Dotpart Label Studio نیست.")

    latest = manifest.get("version")
    latest_key = _version_key(latest)
    if latest_key <= installed_key:
        return None

    installer = manifest.get("installer")
    if not isinstance(installer, dict):
        raise UpdateError("اطلاعات نصب‌کننده در فید وجود ندارد.")

    installer_url = installer.get("url")
    if not isinstance(installer_url, str):
        raise UpdateError("نشانی نصب‌کننده معتبر نیست.")
    _validate_update_url(installer_url)

    digest = installer.get("sha256")
    if not isinstance(digest, str) or not _SHA256_PATTERN.fullmatch(digest):
        raise UpdateError("SHA-256 نصب‌کننده در فید معتبر نیست.")

    try:
        size = int(installer.get("size_bytes"))
    except (TypeError, ValueError) as exc:
        raise UpdateError("اندازه نصب‌کننده در فید معتبر نیست.") from exc
    if size <= 0 or size > MAX_INSTALLER_BYTES:
        raise UpdateError("اندازه نصب‌کننده خارج از محدوده مجاز است.")

    filename = installer.get("filename")
    if not isinstance(filename, str):
        filename = Path(unquote(urlsplit(installer_url).path)).name
    if not _INSTALLER_PATTERN.fullmatch(filename):
        raise UpdateError("نام فایل نصب‌کننده معتبر نیست.")
    if not filename.endswith(f"-{latest}-x64.exe"):
        raise UpdateError("نسخه نام فایل نصب‌کننده با نسخه اعلام‌شده یکسان نیست.")

    expected_path = (
        f"/{_REPOSITORY_PATH}/releases/download/v{latest}/{filename}"
    )
    if urlsplit(installer_url).path != expected_path:
        raise UpdateError("مسیر نصب‌کننده با Release نسخه اعلام‌شده مطابقت ندارد.")

    notes = manifest.get("release_notes", "")
    published = manifest.get("published_at", "")
    if not isinstance(notes, str) or not isinstance(published, str):
        raise UpdateError("توضیحات انتشار در فید معتبر نیست.")

    return UpdateInfo(
        current_version=installed_version,
        version=latest,
        release_notes=notes,
        published_at=published,
        installer_url=installer_url,
        installer_sha256=digest.lower(),
        installer_size=size,
        installer_filename=filename,
    )


def download_verified_installer(
    update: UpdateInfo,
    destination_dir: str | Path,
    progress: ProgressCallback | None = None,
) -> Path:
    """Download the full installer and verify its length and SHA-256 before use."""
    target_dir = Path(destination_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / update.installer_filename
    partial = target.with_suffix(target.suffix + ".part")
    digest = hashlib.sha256()
    received = 0

    try:
        with _open_https(update.installer_url, timeout=30) as response:
            header_length = response.headers.get("Content-Length")
            if header_length:
                try:
                    remote_length = int(header_length)
                except ValueError as exc:
                    raise UpdateError("اندازه پاسخ سرور معتبر نیست.") from exc
                if remote_length != update.installer_size:
                    raise UpdateError("اندازه فایل دریافتی با فید نسخه یکسان نیست.")

            with partial.open("wb") as stream:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > MAX_INSTALLER_BYTES or received > update.installer_size:
                        raise UpdateError("حجم فایل دریافتی از مقدار مجاز بیشتر است.")
                    digest.update(chunk)
                    stream.write(chunk)
                    if progress is not None:
                        progress(received, update.installer_size)

        if received != update.installer_size:
            raise UpdateError("دانلود کامل نشد؛ اندازه فایل با مقدار اعلام‌شده مطابقت ندارد.")
        if digest.hexdigest().lower() != update.installer_sha256:
            raise UpdateError("اعتبارسنجی SHA-256 نصب‌کننده ناموفق بود.")

        partial.replace(target)
        return target
    except Exception:
        try:
            partial.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def app_data_directory() -> Path:
    root = os.environ.get("LOCALAPPDATA")
    if root:
        return Path(root) / "Dotpart" / "Label Studio"
    return Path.home() / ".dotpart" / "label-studio"


def launch_update_installer(installer_path: str | Path) -> None:
    """Start the installed PowerShell hand-off helper, then let the app exit."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        raise UpdateError("نصب خودکار فقط در نسخه نصب‌شده ویندوز فعال است.")

    executable = Path(sys.executable).resolve()
    install_dir = executable.parent
    installer = Path(installer_path).resolve()
    if not installer.is_file():
        raise UpdateError("فایل نصب‌کننده در مسیر موقت پیدا نشد.")

    bundle_root = Path(getattr(sys, "_MEIPASS", executable.parent))
    bundled_helper = bundle_root / "dotpart" / "resources" / "Install-DotpartUpdate.ps1"
    if not bundled_helper.is_file():
        bundled_helper = Path(__file__).parent / "resources" / "Install-DotpartUpdate.ps1"
    if not bundled_helper.is_file():
        raise UpdateError("ابزار امن اجرای نصب‌کننده در بسته برنامه وجود ندارد.")

    update_dir = app_data_directory() / "updates" / installer.parent.name
    update_dir.mkdir(parents=True, exist_ok=True)
    helper = update_dir / "Install-DotpartUpdate.ps1"
    shutil.copy2(bundled_helper, helper)
    log_path = app_data_directory() / "logs" / "in-app-update.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    powershell = shutil.which("powershell.exe") or "powershell.exe"
    command = [
        powershell,
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-WindowStyle",
        "Hidden",
        "-File",
        str(helper),
        "-InstallerPath",
        str(installer),
        "-ProcessId",
        str(os.getpid()),
        "-InstallDir",
        str(install_dir),
        "-ExecutablePath",
        str(executable),
        "-LogPath",
        str(log_path),
    ]
    flags = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | getattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200
    )
    try:
        subprocess.Popen(
            command,
            cwd=str(install_dir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=flags,
        )
    except OSError as exc:
        raise UpdateError(f"اجرای نصب‌کننده به‌روزرسانی ممکن نشد: {exc}") from exc
