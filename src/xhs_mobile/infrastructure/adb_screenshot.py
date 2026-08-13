from __future__ import annotations

from io import BytesIO
from typing import Any

from xhs_mobile.device import ScreenshotFrame


class AdbScreenshotCapture:
    """Capture the current Android display through adbutils screencap."""

    def __init__(self, client: Any | None = None) -> None:
        if client is None:
            import adbutils

            client = adbutils.adb
        self._client = client

    def capture(self, serial: str) -> ScreenshotFrame:
        requested = serial.strip()
        if not requested:
            raise ValueError("An explicit Android serial is required")
        image = self._client.device(serial=requested).screenshot(error_ok=False)
        output = BytesIO()
        image.save(output, format="PNG")
        width, height = image.size
        return ScreenshotFrame(png=output.getvalue(), width=int(width), height=int(height))
