from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from dotpart.update_service import (
    APP_ID,
    APP_NAME,
    UpdateError,
    UpdateInfo,
    _version_key,
    check_for_update,
    download_verified_installer,
)


class FakeResponse:
    def __init__(self, payload: bytes, url: str, headers: dict[str, str] | None = None):
        self.payload = payload
        self.url = url
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            result, self.payload = self.payload, b""
            return result
        result, self.payload = self.payload[:size], self.payload[size:]
        return result

    def geturl(self) -> str:
        return self.url

    def close(self) -> None:
        pass


def _manifest(version: str = "0.2.4", installer_bytes: bytes = b"setup") -> dict:
    filename = f"DotpartLabelStudio-Setup-{version}-x64.exe"
    return {
        "schema_version": 1,
        "app_id": APP_ID,
        "app_name": APP_NAME,
        "channel": "stable",
        "version": version,
        "published_at": "2026-12-01T10:00:00Z",
        "release_notes": "Update tests",
        "installer": {
            "filename": filename,
            "url": (
                "https://dotpart.ir/wp-content/uploads/dotpart-label-studio/"
                f"{version}/{filename}"
            ),
            "sha256": hashlib.sha256(installer_bytes).hexdigest(),
            "size_bytes": len(installer_bytes),
        },
    }


def test_version_key_orders_numeric_versions() -> None:
    assert _version_key("0.2.10") > _version_key("0.2.9")
    assert _version_key("1.0") == _version_key("1.0.0")


def test_check_for_update_returns_valid_new_release(monkeypatch) -> None:
    payload = json.dumps(_manifest()).encode()
    response = FakeResponse(payload, "https://dotpart.ir/wp-content/uploads/stable.json")
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    result = check_for_update("0.2.3")

    assert result is not None
    assert result.version == "0.2.4"
    assert result.current_version == "0.2.3"
    assert result.installer_filename == "DotpartLabelStudio-Setup-0.2.4-x64.exe"


def test_check_for_update_returns_none_when_current_is_latest(monkeypatch) -> None:
    payload = json.dumps(_manifest("0.2.3")).encode()
    response = FakeResponse(payload, "https://dotpart.ir/wp-content/uploads/stable.json")
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    assert check_for_update("0.2.3") is None


def test_private_or_untrusted_download_hosts_are_rejected(monkeypatch) -> None:
    manifest = _manifest()
    manifest["installer"]["url"] = "https://example.com/installer.exe"
    response = FakeResponse(
        json.dumps(manifest).encode(),
        "https://dotpart.ir/wp-content/uploads/stable.json",
    )
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    with pytest.raises(UpdateError, match="dotpart.ir"):
        check_for_update("0.2.3")


def test_installer_path_must_match_the_versioned_dotpart_release_directory(
    monkeypatch,
) -> None:
    manifest = _manifest()
    manifest["installer"]["url"] = "https://dotpart.ir/uploads/installer.exe"
    response = FakeResponse(
        json.dumps(manifest).encode(),
        "https://dotpart.ir/wp-content/uploads/stable.json",
    )
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    with pytest.raises(UpdateError, match="مسیر استاندارد"):
        check_for_update("0.2.3")


def test_wrong_product_identity_is_rejected(monkeypatch) -> None:
    manifest = _manifest()
    manifest["app_id"] = "{00000000-0000-0000-0000-000000000000}"
    response = FakeResponse(
        json.dumps(manifest).encode(),
        "https://dotpart.ir/wp-content/uploads/stable.json",
    )
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    with pytest.raises(UpdateError, match="فید معتبر"):
        check_for_update("0.2.3")


def test_installer_download_checks_sha256_and_size(tmp_path: Path, monkeypatch) -> None:
    content = b"verified installer payload"
    update = UpdateInfo(
        current_version="0.2.3",
        version="0.2.4",
        release_notes="",
        published_at="",
        installer_url="https://dotpart.ir/0.2.4/setup.exe",
        installer_sha256=hashlib.sha256(content).hexdigest(),
        installer_size=len(content),
        installer_filename="DotpartLabelStudio-Setup-0.2.4-x64.exe",
    )
    response = FakeResponse(
        content,
        "https://dotpart.ir/0.2.4/setup.exe",
        {"Content-Length": str(len(content))},
    )
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    downloaded = download_verified_installer(update, tmp_path)

    assert downloaded.read_bytes() == content
    assert not downloaded.with_suffix(".exe.part").exists()


def test_installer_download_removes_partial_file_on_hash_failure(
    tmp_path: Path, monkeypatch
) -> None:
    content = b"unexpected payload"
    update = UpdateInfo(
        current_version="0.2.3",
        version="0.2.4",
        release_notes="",
        published_at="",
        installer_url="https://dotpart.ir/0.2.4/setup.exe",
        installer_sha256="0" * 64,
        installer_size=len(content),
        installer_filename="DotpartLabelStudio-Setup-0.2.4-x64.exe",
    )
    response = FakeResponse(content, "https://dotpart.ir/0.2.4/setup.exe")
    monkeypatch.setattr("dotpart.update_service.urlopen", lambda *_args, **_kwargs: response)

    with pytest.raises(UpdateError, match="SHA-256"):
        download_verified_installer(update, tmp_path)

    assert not (tmp_path / update.installer_filename).exists()
    assert not (tmp_path / (update.installer_filename + ".part")).exists()


def test_non_numeric_version_is_rejected() -> None:
    with pytest.raises(UpdateError):
        _version_key("latest")
