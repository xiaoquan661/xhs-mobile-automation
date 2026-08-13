from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from xhs_mobile.cli import capture_screen
from xhs_mobile.device import DeviceRecord, ScreenshotFrame
from xhs_mobile.infrastructure import AdbScreenshotCapture
from xhs_mobile.storage import AppPaths

PNG = b"\x89PNG\r\n\x1a\nexample"


class FakeInventory:
    def list(self) -> tuple[DeviceRecord, ...]:
        return (DeviceRecord("PHONE-001", "device", "product", "model", "device", "1"),)


class FakeCapture:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def capture(self, serial: str) -> ScreenshotFrame:
        self.calls.append(serial)
        return ScreenshotFrame(PNG, 720, 1600)


def test_capture_requires_explicit_evidence_and_writes_nothing(tmp_path: Path) -> None:
    capture = FakeCapture()
    paths = AppPaths(tmp_path / "runtime")
    with pytest.raises(PermissionError, match="save-evidence"):
        capture_screen(
            "PHONE-001",
            explicit_evidence=False,
            inventory=FakeInventory(),
            capture=capture,
            paths=paths,
        )
    assert capture.calls == []
    assert not paths.root.exists()


def test_capture_writes_png_only_to_runtime_screenshot_directory(tmp_path: Path) -> None:
    capture = FakeCapture()
    paths = AppPaths(tmp_path / "runtime")
    result = capture_screen(
        "PHONE-001",
        explicit_evidence=True,
        inventory=FakeInventory(),
        capture=capture,
        paths=paths,
    )
    output = Path(result["evidence_path"])
    assert capture.calls == ["PHONE-001"]
    assert output.parent == paths.screenshots.resolve()
    assert output.read_bytes() == PNG
    assert result["width"] == 720
    assert result["height"] == 1600
    assert result["evidence_saved"] is True


@dataclass
class FakeImage:
    size: tuple[int, int] = (720, 1600)

    def save(self, output, format: str) -> None:
        assert format == "PNG"
        output.write(PNG)


class FakeAdbDevice:
    def screenshot(self, *, error_ok: bool):
        assert error_ok is False
        return FakeImage()


class FakeAdbClient:
    def device(self, *, serial: str):
        assert serial == "PHONE-001"
        return FakeAdbDevice()


def test_adb_capture_uses_real_adbutils_shape() -> None:
    frame = AdbScreenshotCapture(FakeAdbClient()).capture("PHONE-001")
    assert frame.png == PNG
    assert (frame.width, frame.height) == (720, 1600)
