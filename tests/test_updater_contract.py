from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPDATER = (ROOT / "scripts" / "Apply-DotpartUpdate.ps1").read_text(encoding="utf-8")
PACKAGE_BUILDER = (ROOT / "scripts" / "create_update_package.ps1").read_text(encoding="utf-8")
INSTALLER = (ROOT / "installer" / "DotpartLabelStudio.iss").read_text(encoding="utf-8")


def test_updater_verifies_registered_product_version_and_install_path() -> None:
    assert "DisplayName" in UPDATER
    assert "DisplayVersion" in UPDATER
    assert "InstallLocation" in UPDATER
    assert "'Inno Setup: App Path'" in UPDATER
    assert "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}" in UPDATER


def test_updater_accepts_default_inno_setup_display_name_variants() -> None:
    assert '"$($manifest.appName) $($manifest.fromVersion)"' in UPDATER
    assert '"$($manifest.appName) version $($manifest.fromVersion)"' in UPDATER
    assert "$validDisplayNames -contains $candidateDisplayName" in UPDATER
    assert '[string]$candidate.DisplayVersion -eq [string]$manifest.fromVersion' in UPDATER


def test_different_010_build_hash_does_not_block_a_verified_upgrade() -> None:
    mismatch_block = UPDATER.split(
        "if ($actualBaseHash -ne [string]$manifest.baseExecutableSha256) {",
        maxsplit=1,
    )[1].split("} else {", maxsplit=1)[0]
    assert "Write-Warning" in mismatch_block
    assert "throw" not in mismatch_block


def test_update_package_uses_versioned_manifest_and_inno_app_id() -> None:
    assert "formatVersion = 2" in PACKAGE_BUILDER
    assert 'appId = "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}"' in PACKAGE_BUILDER
    assert "targetExecutableSha256" in PACKAGE_BUILDER

 
def test_windows_package_build_executes_the_delta_against_the_baseline() -> None:
    assert "& $updater -InstallDir $BaselineInstallDir" in PACKAGE_BUILDER
    assert "$updatedExecutableHash -ne $targetExecutableHash" in PACKAGE_BUILDER
    assert "End-to-end differential update validation passed." in PACKAGE_BUILDER


def test_future_installations_use_a_stable_uninstall_display_name() -> None:
    assert "UninstallDisplayName={#MyAppName}" in INSTALLER
