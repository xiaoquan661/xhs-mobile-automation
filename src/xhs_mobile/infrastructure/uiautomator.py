from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from xhs_mobile.device import DeviceInfo, DeviceKey, ElementInfo, UiQuery


class UiautomatorSession:
    """Android UI adapter around the published uiautomator2 package."""

    def __init__(self, serial: str, device: Any) -> None:
        if not serial.strip():
            raise ValueError("An explicit Android serial is required")
        self._serial = serial.strip()
        self._device = device

    @classmethod
    def connect(cls, serial: str, connector: Callable[[str], Any] | None = None) -> UiautomatorSession:
        if connector is None:
            import uiautomator2 as u2

            connector = u2.connect
        return cls(serial, connector(serial))

    @property
    def serial(self) -> str:
        return self._serial

    def info(self) -> DeviceInfo:
        raw_info = dict(self._device.info or {})
        current = dict(self._device.app_current() or {})
        width, height = self._device.window_size()
        return DeviceInfo(
            serial=self.serial,
            width=int(width),
            height=int(height),
            current_package=str(current.get("package") or raw_info.get("currentPackageName") or ""),
            current_activity=str(current.get("activity") or ""),
            screen_on=bool(raw_info.get("screenOn", True)),
        )

    def hierarchy(self) -> str:
        return str(self._device.dump_hierarchy(compressed=True))

    def wake(self) -> None:
        self._device.screen_on()

    def launch_app(
        self,
        package: str,
        activity: str | None = None,
        *,
        wait: bool = True,
        stop: bool = False,
    ) -> None:
        if not package.strip():
            raise ValueError("package must not be blank")
        self._device.app_start(package.strip(), activity=activity, wait=wait, stop=stop)

    def stop_app(self, package: str) -> None:
        if not package.strip():
            raise ValueError("package must not be blank")
        self._device.app_stop(package.strip())

    def wait_app(self, package: str, timeout: float = 20.0, *, front: bool = True) -> bool:
        if not package.strip():
            raise ValueError("package must not be blank")
        if timeout < 0:
            raise ValueError("timeout must not be negative")
        return bool(self._device.app_wait(package.strip(), timeout=timeout, front=front))

    def press(self, key: DeviceKey) -> None:
        self._device.press(key.value)

    def tap(self, x: int | float, y: int | float) -> None:
        self._device.click(x, y)

    def swipe(
        self,
        start_x: int | float,
        start_y: int | float,
        end_x: int | float,
        end_y: int | float,
        duration: float = 0.2,
    ) -> None:
        if duration <= 0:
            raise ValueError("duration must be positive")
        self._device.swipe(start_x, start_y, end_x, end_y, duration=duration)

    def wait_element(self, query: UiQuery, timeout: float = 10.0) -> bool:
        if timeout < 0:
            raise ValueError("timeout must not be negative")
        return bool(self._selector(query).wait(timeout=timeout))

    def element_info(self, query: UiQuery, timeout: float = 0.0) -> ElementInfo | None:
        selector = self._selector(query)
        if not bool(selector.wait(timeout=timeout)):
            return None
        raw = dict(selector.info or {})
        return ElementInfo(
            text=str(raw.get("text") or ""),
            description=str(raw.get("contentDescription") or raw.get("content-desc") or ""),
            resource_id=str(raw.get("resourceName") or raw.get("resource-id") or ""),
            class_name=str(raw.get("className") or raw.get("class") or ""),
            bounds=_parse_bounds(raw.get("bounds")),
            clickable=bool(raw.get("clickable", False)),
            enabled=bool(raw.get("enabled", True)),
            selected=bool(raw.get("selected", False)),
        )

    def tap_element(self, query: UiQuery, timeout: float = 10.0) -> None:
        selector = self._required_selector(query, timeout)
        selector.click(timeout=0)

    def clear_element(self, query: UiQuery, timeout: float = 10.0) -> None:
        selector = self._required_selector(query, timeout)
        selector.clear_text(timeout=0)

    def set_element_text(self, query: UiQuery, text: str, *, clear: bool = True, timeout: float = 10.0) -> None:
        selector = self._required_selector(query, timeout)
        if clear:
            selector.clear_text(timeout=0)
        selector.set_text(text, timeout=0)

    def _required_selector(self, query: UiQuery, timeout: float) -> Any:
        selector = self._selector(query)
        if not bool(selector.wait(timeout=timeout)):
            raise TimeoutError(f"UI element not found within {timeout:g}s: {query!r}")
        return selector

    def _selector(self, query: UiQuery) -> Any:
        values = {
            "text": query.text,
            "textContains": query.text_contains,
            "className": query.class_name,
            "resourceId": query.resource_id,
            "description": query.description,
            "descriptionContains": query.description_contains,
            "instance": query.instance,
        }
        return self._device(**{key: value for key, value in values.items() if value is not None})


def _parse_bounds(value: Any) -> tuple[int, int, int, int] | None:
    if isinstance(value, Mapping):
        try:
            left = int(value["left"])
            top = int(value["top"])
            right = int(value["right"])
            bottom = int(value["bottom"])
        except (KeyError, TypeError, ValueError):
            return None
        return (left, top, right, bottom) if right > left and bottom > top else None
    if isinstance(value, (list, tuple)) and len(value) == 4:
        try:
            left, top, right, bottom = (int(item) for item in value)
        except (TypeError, ValueError):
            return None
        return (left, top, right, bottom) if right > left and bottom > top else None
    return None
