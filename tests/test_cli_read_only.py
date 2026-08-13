from dataclasses import dataclass

from xhs_mobile.cli import inspect_device, list_devices
from xhs_mobile.device import DeviceRecord


class FakeInventory:
    def list(self) -> tuple[DeviceRecord, ...]:
        return (
            DeviceRecord(
                serial="PHONE-001",
                state="device",
                product="dandelion",
                model="M2006C3LC",
                device="dandelion",
                transport_id="2",
            ),
        )


@dataclass
class FakeU2Device:
    info: dict

    def app_current(self) -> dict[str, str]:
        return {"package": "com.xingin.xhs", "activity": "com.xingin.matrix.notedetail.NoteDetailActivity"}

    def window_size(self) -> tuple[int, int]:
        return 720, 1600

    def dump_hierarchy(self, compressed: bool) -> str:
        assert compressed is True
        return '<hierarchy rotation="0"><node text="说点什么..." content-desc="" /></hierarchy>'


def test_devices_and_inspect_outputs_are_read_only_and_do_not_embed_ui_xml() -> None:
    inventory = FakeInventory()
    devices = list_devices(inventory)
    report = inspect_device(
        "PHONE-001",
        inventory=inventory,
        connector=lambda serial: FakeU2Device({"screenOn": True, "currentPackageName": "com.xingin.xhs"}),
    )
    assert devices["evidence_saved"] is False
    assert report["read_only"] is True
    assert report["evidence_saved"] is False
    assert report["page"] == "note_detail"
    assert "hierarchy" not in report
    assert "说点什么" not in str(report)
