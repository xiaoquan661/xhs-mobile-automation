from dataclasses import dataclass

import pytest

from xhs_mobile.infrastructure.adb_inventory import AdbDeviceInventory, DeviceSelectionError, require_device


@dataclass
class FakeAdbInfo:
    serial: str
    state: str
    tags: dict[str, str]


class FakeAdbClient:
    def __init__(self, records: list[FakeAdbInfo]) -> None:
        self.records = records
        self.extended_requested = False

    def list(self, extended: bool = False) -> list[FakeAdbInfo]:
        self.extended_requested = extended
        return self.records


def test_inventory_preserves_extended_device_identity() -> None:
    client = FakeAdbClient(
        [
            FakeAdbInfo(
                "PHONE-001",
                "device",
                {"product": "dandelion", "model": "M2006C3LC", "device": "dandelion", "transport_id": "2"},
            )
        ]
    )
    records = AdbDeviceInventory(client).list()
    assert client.extended_requested is True
    assert records[0].serial == "PHONE-001"
    assert records[0].model == "M2006C3LC"
    assert records[0].transport_id == "2"


def test_device_selection_never_guesses() -> None:
    records = AdbDeviceInventory(
        FakeAdbClient(
            [
                FakeAdbInfo("PHONE-001", "device", {}),
                FakeAdbInfo("PHONE-002", "device", {}),
            ]
        )
    ).list()
    with pytest.raises(DeviceSelectionError, match="explicit"):
        require_device(records, "")
    assert require_device(records, "PHONE-002").serial == "PHONE-002"


def test_unauthorized_or_missing_device_is_rejected() -> None:
    records = AdbDeviceInventory(FakeAdbClient([FakeAdbInfo("PHONE-001", "unauthorized", {})])).list()
    with pytest.raises(DeviceSelectionError, match="not ready"):
        require_device(records, "PHONE-001")
    with pytest.raises(DeviceSelectionError, match="not connected"):
        require_device(records, "PHONE-404")
