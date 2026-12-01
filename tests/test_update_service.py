from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.request import Request

import pytest

from dotpart.update_service import (
    APP_ID,
    APP_NAME,
    UPDATE_MANIFEST_URL,
    UpdateError,
    UpdateInfo,
    _SafeRedirectHandler,
    _validate_update_url,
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


def _installer_url(version: str, filename: str) -> str:
    return (
        "https://github.com/Sepehrrhn/dotpart-label-studio/releases/"
        f"download/v{version}/{filename}"
    )


def _asset_url() -> str:
    return (
        "https://release-assets.githubusercontent.com/"
        "github-production-release-asset/123/abcdef"
        "?token=temporary-signature"
    )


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
            "url": _installer_url(version, filename),
            "sha256": hashlib.sha256(installer_bytes).hexdigest(),
            "size_bytes": len(installer_bytes),
        },
    }


def test_version_key_orders_numeric_versions() -> None:
    assert _version_key("0.2.10") > _version_key("0.2.9")
    assert _version_key("1.0") == _version_key("1.0.0")


def test_manifest_url_targets_latest_stable_github_release() -> None:
    assert UPDATE_MANIFEST_URL == (
        "https://github.com/Sepehrrhn/dotpart-label-studio/"
        "releases/latest/download/stable.json"
    )


def test_check_for_update_returns_valid_new_release(monkeypatch) -> None:
    payload = json.dumps(_manifest()).encode()
    response = FakeResponse(payload, _asset_url())
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    result = check_for_update("0.2.3")

    assert result is not None
    assert result.version == "0.2.4"
    assert result.current_version == "0.2.3"
    assert result.installer_filename == "DotpartLabelStudio-Setup-0.2.4-x64.exe"
    assert result.installer_url == _installer_url(
        "0.2.4", "DotpartLabelStudio-Setup-0.2.4-x64.exe"
    )


def test_check_for_update_returns_none_when_current_is_latest(monkeypatch) -> None:
    payload = json.dumps(_manifest("0.2.3")).encode()
    response = FakeResponse(payload, _asset_url())
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    assert check_for_update("0.2.3") is None


def test_untrusted_installer_hosts_are_rejected(monkeypatch) -> None:
    manifest = _manifest()
    manifest["installer"]["url"] = "https://example.com/installer.exe"
    response = FakeResponse(json.dumps(manifest).encode(), _asset_url())
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    with pytest.raises(UpdateError, match="GitHub Releases"):
        check_for_update("0.2.3")


def test_installer_path_must_match_the_versioned_release_asset(monkeypatch) -> None:
    manifest = _manifest()
    manifest["installer"]["url"] = (
        "https://github.com/Sepehrrhn/dotpart-label-studio/"
        "releases/download/v0.2.4/not-the-installer.exe"
    )
    response = FakeResponse(json.dumps(manifest).encode(), _asset_url())
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    with pytest.raises(UpdateError, match="مسیر URL"):
        check_for_update("0.2.3")


def test_manifest_url_cannot_be_overridden_to_another_github_path() -> None:
    with pytest.raises(UpdateError, match="مسیر URL"):
        check_for_update(
            "0.2.3",
            "https://github.com/Sepehrrhn/dotpart-label-studio/blob/main/README.md",
        )


def test_wrong_product_identity_is_rejected(monkeypatch) -> None:
    manifest = _manifest()
    manifest["app_id"] = "{00000000-0000-0000-0000-000000000000}"
    response = FakeResponse(json.dumps(manifest).encode(), _asset_url())
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    with pytest.raises(UpdateError, match="فید معتبر"):
        check_for_update("0.2.3")


def test_release_asset_hosts_are_allowed_only_after_a_redirect() -> None:
    with pytest.raises(UpdateError, match="تغییرمسیر"):
        _validate_update_url(_asset_url())

    _validate_update_url(_asset_url(), allow_release_asset_hosts=True)


def test_redirect_to_untrusted_host_is_rejected_before_following() -> None:
    handler = _SafeRedirectHandler()
    request = Request(UPDATE_MANIFEST_URL)

    with pytest.raises(UpdateError, match="GitHub Releases"):
        handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "https://attacker.example/installer.exe",
        )


def test_redirect_to_github_release_asset_host_is_allowed() -> None:
    handler = _SafeRedirectHandler()
    request = Request(UPDATE_MANIFEST_URL)

    redirected = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        _asset_url(),
    )

    assert redirected is not None
    assert redirected.full_url.startswith("https://release-assets.githubusercontent.com/")


def test_installer_download_checks_sha256_and_size(tmp_path: Path, monkeypatch) -> None:
    content = b"verified installer payload"
    filename = "DotpartLabelStudio-Setup-0.2.4-x64.exe"
    update = UpdateInfo(
        current_version="0.2.3",
        version="0.2.4",
        release_notes="",
        published_at="",
        installer_url=_installer_url("0.2.4", filename),
        installer_sha256=hashlib.sha256(content).hexdigest(),
        installer_size=len(content),
        installer_filename=filename,
    )
    response = FakeResponse(
        content,
        _asset_url(),
        {"Content-Length": str(len(content))},
    )
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    downloaded = download_verified_installer(update, tmp_path)

    assert downloaded.read_bytes() == content
    assert not downloaded.with_suffix(".exe.part").exists()


def test_installer_download_removes_partial_file_on_hash_failure(
    tmp_path: Path, monkeypatch
) -> None:
    content = b"unexpected payload"
    filename = "DotpartLabelStudio-Setup-0.2.4-x64.exe"
    update = UpdateInfo(
        current_version="0.2.3",
        version="0.2.4",
        release_notes="",
        published_at="",
        installer_url=_installer_url("0.2.4", filename),
        installer_sha256="0" * 64,
        installer_size=len(content),
        installer_filename=filename,
    )
    response = FakeResponse(content, _asset_url())
    monkeypatch.setattr(
        "dotpart.update_service._open_response",
        lambda *_args, **_kwargs: response,
    )

    with pytest.raises(UpdateError, match="SHA-256"):
        download_verified_installer(update, tmp_path)

    assert not (tmp_path / update.installer_filename).exists()
    assert not (tmp_path / (update.installer_filename + ".part")).exists()


def test_non_numeric_version_is_rejected() -> None:
    with pytest.raises(UpdateError):
        _version_key("latest")
