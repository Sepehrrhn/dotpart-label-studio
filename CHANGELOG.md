# Changelog

## 0.2.3
- Read iBoot's Recovery/DFU serial descriptor through a raw USB GET_DESCRIPTOR request with LANGID zero, avoiding PyUSB's failing LANGID enumeration path on affected Windows devices.
- Retry transient USB descriptor reads, validate the returned string descriptor, and keep Recovery/DFU mode detection successful even when the descriptor remains unavailable.
- Use USB bus/address plus product ID for lightweight Recovery presence polling instead of querying serial strings every 2.5 seconds.
- Report Lockdown MCProtectedError as an MDM policy restriction without incorrectly diagnosing Activation Lock.
- Remove generic Activation Lock/Setup Assistant warnings when the device state has not established either condition.
- Add unit coverage for raw descriptor reads, retry and malformed responses, and MDM-specific Lockdown errors.
- Build differential updates from both 0.1.0 and 0.2.2 to 0.2.3.
- Check for stable updates silently at application startup and expose the available version in the main window.
- Add a one-click in-app update flow with progress reporting, exact GitHub Release URL validation, pre-follow redirect allowlisting, installer size/SHA-256 verification, silent Inno Setup hand-off and application restart.
- Read the stable update manifest from the latest public GitHub Release and download the version-pinned installer asset without embedding GitHub credentials.
- Generate the release manifest from the built installer and publish it alongside the full installer; make CI/release workflows derive the app version from \`pyproject.toml\`.

## 0.2.2
- Fix differential updates for existing 0.1.0 installations whose Inno Setup Apps & Features display name includes the version suffix.
- Accept only the known Dotpart display-name variants while continuing to require the exact installed DisplayVersion and AppId.
- Read the installation directory from InstallLocation, with Inno Setup: App Path as a fallback.
- Set a stable, version-independent uninstall display name for future full installations.
- Add contract tests and a Windows end-to-end check that applies the generated delta to a temporary 0.1.0 installation and verifies the final executable hash.

## 0.2.1
- Fix differential updates for valid 0.1.0 installations whose executable was built from a different CI build.
- Verify the Inno Setup AppId, Windows DisplayVersion and registered install location instead of requiring an identical baseline executable hash.
- Keep SHA-256 verification mandatory for every packaged file and the final 0.2.1 executable.
- Detect the actual registered installation directory, including non-default install locations.
- Retain pre-update backups and rollback handling.

## 0.2.0
- Replaced the wide 11-column device result table with responsive, selectable device cards; all identification fields remain readable without horizontal scrolling.
- Refreshed the main application shell, tab styling, status surface and default window dimensions for normal-window use.
- Added user-confirmed Trust/Pairing as a separate action; automatic USB polling and regular scans still never pair.
- Added a differential Windows update package from 0.1.0 to 0.2.0 that includes only changed/new application files.
- Added SHA-256 verification, base-build compatibility checks, pre-update backups and rollback handling to the update launcher.
- Kept the full Setup installer as a recovery path; user database and templates remain outside the installation directory.
- Added responsive field-layout regression coverage.

## 0.1.0-dev
- Initial modular Windows project scaffold.
- Added first-run prerequisite wizard and Apple Mobile Device Service checks.
- Added official Microsoft App Installer / WinGet bootstrap flow and Apple publisher verification.
- Added read-only Normal Mode device discovery with automatic pairing disabled.
- Added read-only Recovery/DFU USB descriptor scanner and hardware profile matching.
- Added local SQLite board inventory with DP identifiers and safe capacity separation.
- Added automatic USB connection monitoring and duplicate board protection.
- Added 2.5-second read-only presence polling for Normal/Recovery/DFU; full scans run only on connection-state changes.
- Setup Wizard automatically starts the Apple USB prerequisite flow when Apple Mobile Device Support is missing or stopped.
- Kept periodic USB presence polling separate from Lockdown reads; automatic pairing remains disabled.
- Changed CI to read-only repository permissions and Windows packaging on pull requests.
- Added manual board record editing and CSV/Excel import/export with identifier preservation.
- Added versioned label templates, dynamic field bindings and portable image assets.
- Added visual label designer with editable text, shapes, images, QR and barcode elements.
- Added millimetre-based renderer shared by PDF and direct printer output.
- Added A4/A5/Letter/Legal/custom sheet layout and multi-page batch printing.
- Added printer calibration PDF and per-printer scale/offset profiles.
- Added GitHub Actions CI and Windows packaging workflows.
