# Changelog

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
- Added GitHub Actions CI and Windows packaging workflows for Setup and Portable ZIP.
