from __future__ import annotations

import argparse
import asyncio
import json
import platform
import sys

from dotpart.device.detection import detect_all_devices
from dotpart.setup.prerequisites import check_prerequisites


async def _run(json_output: bool) -> int:
    checks = check_prerequisites()
    result = await detect_all_devices()
    payload = {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "checks": [check.to_dict() for check in checks],
        "transport_available": result.transport_available,
        "recovery_backend_available": result.recovery_backend_available,
        "message": result.message,
        "warnings": result.warnings,
        "devices": [device.to_safe_dict() for device in result.devices],
    }
    if json_output:
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    else:
        print("DOTPART DEVICE DOCTOR")
        print(result.message)
        for check in checks:
            print(f"[{check.status}] {check.title}: {check.detail}")
        for device in result.devices:
            print(json.dumps(device.to_safe_dict(), ensure_ascii=False, indent=2, default=str))
        for warning in result.warnings:
            print(f"WARNING: {warning}")
    return 0 if result.transport_available else 2


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnose Dotpart iPhone USB connectivity")
    parser.add_argument("--json", action="store_true", help="Print redacted JSON diagnostics")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_run(args.json)))


if __name__ == "__main__":
    main()
