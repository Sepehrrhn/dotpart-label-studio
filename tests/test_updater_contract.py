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


def test_updater_uses_the_fixed_app_id_not_a_version_dependent_display_name() -> None:
    assert '$uninstallKeyName = "$($manifest.appId)_is1"' in UPDATER
    assert '$registrationPath = $registryPath' in UPDATER
    assert "DisplayName must never be used to reject this exact AppId registration" in UPDATER
    assert "$validDisplayNames -contains $candidateDisplayName" not in UPDATER
    assert '$registeredDisplayVersion = [string]$registration.DisplayVersion' in UPDATER


def test_stale_registry_version_requires_an_exact_baseline_executable_hash() -> None:
    assert "if ($registeredDisplayVersion -ne [string]$manifest.fromVersion) {" in UPDATER
    stale_version_block = UPDATER.split(
        "if ($registeredDisplayVersion -ne [string]$manifest.fromVersion) {",
        maxsplit=1,
    )[1].split("    Write-Warning", maxsplit=1)[0]
    assert "if ($actualBaseHash -ne $expectedBaseHash)" in stale_version_block
    assert "No files were changed." in stale_version_block
    assert "matches the exact $($manifest.fromVersion) baseline" in UPDATER


def test_different_010_build_hash_does_not_block_a_verified_upgrade() -> None:
    mismatch_block = UPDATER.split(
        "} elseif ($actualBaseHash -ne $expectedBaseHash) {",
        maxsplit=1,
    )[1].split("} else {", maxsplit=1)[0]
    assert "Write-Warning" in mismatch_block
    assert "throw" not in mismatch_block


def test_successful_update_changes_windows_display_version_and_rolls_back_on_failure() -> None:
    assert 'Set-ItemProperty -LiteralPath $registrationPath -Name "DisplayVersion" -Value ([string]$manifest.toVersion)' in UPDATER
    assert "$registryVersionUpdated = $true" in UPDATER
    assert "$registeredDisplayVersion" in UPDATER
    assert "The previous Windows DisplayVersion could not be restored automatically" in UPDATER


def test_update_package_uses_versioned_manifest_and_inno_app_id() -> None:
    assert "formatVersion = 2" in PACKAGE_BUILDER
    assert 'appId = "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}"' in PACKAGE_BUILDER
    assert "targetExecutableSha256" in PACKAGE_BUILDER


def test_windows_package_build_executes_the_delta_against_the_baseline() -> None:
    assert "& $updater -InstallDir $BaselineInstallDir" in PACKAGE_BUILDER
    assert "$updatedExecutableHash -ne $targetExecutableHash" in PACKAGE_BUILDER
    assert 'if ($FromVersion -eq "0.2.2")' in PACKAGE_BUILDER
    assert 'Set-ItemProperty -LiteralPath $testRegistrationPath -Name "DisplayVersion" -Value "0.1.0"' in PACKAGE_BUILDER
    assert 'Set-ItemProperty -LiteralPath $testRegistrationPath -Name "DisplayName" -Value "Dotpart Label Studio 0.1.0"' in PACKAGE_BUILDER
    assert '$updatedRegistration.DisplayVersion -ne $ToVersion' in PACKAGE_BUILDER
    assert "End-to-end differential update validation passed." in PACKAGE_BUILDER


def test_future_installations_use_a_stable_uninstall_display_name() -> None:
    assert "UninstallDisplayName={#MyAppName}" in INSTALLER
