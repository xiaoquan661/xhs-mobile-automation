from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class DeviceRecord:
    serial: str
    state: str
    product: str
    model: str
    device: str
    transport_id: str


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    serial: str
    width: int
    height: int
    current_package: str
    current_activity: str
    screen_on: bool


class DeviceKey(StrEnum):
    BACK = "back"
    HOME = "home"
    ENTER = "enter"
    RECENT = "recent"


@dataclass(frozen=True, slots=True)
class UiQuery:
    text: str | None = None
    text_contains: str | None = None
    class_name: str | None = None
    resource_id: str | None = None
    description: str | None = None
    description_contains: str | None = None
    instance: int | None = None

    def __post_init__(self) -> None:
        terms = (
            self.text,
            self.text_contains,
            self.class_name,
            self.resource_id,
            self.description,
            self.description_contains,
        )
        if not any(value for value in terms):
            raise ValueError("UiQuery requires at least one selector term")
        if self.instance is not None and self.instance < 0:
            raise ValueError("UiQuery instance must not be negative")


@dataclass(frozen=True, slots=True)
class ElementInfo:
    text: str
    description: str
    resource_id: str
    class_name: str
    bounds: tuple[int, int, int, int] | None
    clickable: bool
    enabled: bool
    selected: bool


@dataclass(frozen=True, slots=True)
class ScreenshotFrame:
    png: bytes
    width: int
    height: int

    def __post_init__(self) -> None:
        if not self.png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("screenshot payload must be PNG data")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("screenshot dimensions must be positive")


@runtime_checkable
class DeviceSession(Protocol):
    @property
    def serial(self) -> str: ...

    def info(self) -> DeviceInfo: ...

    def hierarchy(self) -> str: ...

    def wake(self) -> None: ...

    def launch_app(
        self,
        package: str,
        activity: str | None = None,
        *,
        wait: bool = True,
        stop: bool = False,
    ) -> None: ...

    def stop_app(self, package: str) -> None: ...

    def wait_app(self, package: str, timeout: float = 20.0, *, front: bool = True) -> bool: ...

    def press(self, key: DeviceKey) -> None: ...

    def tap(self, x: int | float, y: int | float) -> None: ...

    def swipe(
        self,
        start_x: int | float,
        start_y: int | float,
        end_x: int | float,
        end_y: int | float,
        duration: float = 0.2,
    ) -> None: ...

    def wait_element(self, query: UiQuery, timeout: float = 10.0) -> bool: ...

    def element_info(self, query: UiQuery, timeout: float = 0.0) -> ElementInfo | None: ...

    def tap_element(self, query: UiQuery, timeout: float = 10.0) -> None: ...

    def clear_element(self, query: UiQuery, timeout: float = 10.0) -> None: ...

    def set_element_text(self, query: UiQuery, text: str, *, clear: bool = True, timeout: float = 10.0) -> None: ...


@runtime_checkable
class DeviceInventory(Protocol):
    def list(self) -> tuple[DeviceRecord, ...]: ...


@runtime_checkable
class ScreenshotCapture(Protocol):
    def capture(self, serial: str) -> ScreenshotFrame: ...
