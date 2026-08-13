from __future__ import annotations

from typing import Any

from xhs_mobile.device import DeviceRecord


class DeviceSelectionError(RuntimeError):
    pass


class AdbDeviceInventory:
    """Read device metadata through the published adbutils client."""

    def __init__(self, client: Any | None = None) -> None:
        if client is None:
            import adbutils

            client = adbutils.adb
        self._client = client

    def list(self) -> tuple[DeviceRecord, ...]:
        records = []
        for item in self._client.list(extended=True):
            tags = dict(getattr(item, "tags", {}) or {})
            records.append(
                DeviceRecord(
                    serial=str(item.serial),
                    state=str(item.state),
                    product=str(tags.get("product") or ""),
                    model=str(tags.get("model") or ""),
                    device=str(tags.get("device") or ""),
                    transport_id=str(tags.get("transport_id") or ""),
                )
            )
        return tuple(records)


def require_device(records: tuple[DeviceRecord, ...], serial: str) -> DeviceRecord:
    requested = serial.strip()
    if not requested:
        raise DeviceSelectionError("An explicit Android serial is required")
    matches = [item for item in records if item.serial == requested]
    if not matches:
        raise DeviceSelectionError(f"Android device is not connected: {requested}")
    record = matches[0]
    if record.state != "device":
        raise DeviceSelectionError(f"Android device is not ready: {requested} ({record.state})")
    return record

