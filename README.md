# Dotpart Label Studio

Standalone Windows application for Dotpart: iPhone board identification, inventory records, customizable label design, and printing.

This repository is being initialized with the first development source snapshot. The application is independent of 3uTools; USB device detection is implemented through Python libraries and native Windows/Apple USB prerequisites.

## Project status

Current source snapshot: 0.1.0-dev.

- Python + PySide6 application foundation
- Initial Setup Wizard and prerequisite checks
- Initial pymobiledevice3 USBMux/Lockdown detection prototype
- Device information normalization and privacy-safe diagnostic output
- Windows build and installer scaffolding
- Unit tests for normalization

The current prototype is not yet validated against a physical iCloud-locked board after restore. IMEI, region, and capacity availability must be confirmed on the target hardware before claiming full automatic identification.

See the full project README and BUILD_STATUS after the source import is complete.
