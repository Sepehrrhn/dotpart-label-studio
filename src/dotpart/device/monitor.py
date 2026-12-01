from __future__ import annotations

from collections.abc import Iterable

DeviceSignature = tuple[str, ...]


def presence_delta(
    current: Iterable[DeviceSignature],
    previous: set[DeviceSignature] | None,
) -> tuple[set[DeviceSignature], set[DeviceSignature]]:
    """Return added and removed USB signatures between successful probes."""
    snapshot = set(current)
    if previous is None:
        return snapshot, set()
    return snapshot - previous, previous - snapshot
