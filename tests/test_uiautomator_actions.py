from __future__ import annotations

from dataclasses import dataclass, field

from xhs_mobile.device import DeviceKey, UiQuery
from xhs_mobile.infrastructure.uiautomator import UiautomatorSession


@dataclass
class FakeSelector:
    calls: list[tuple] = field(default_factory=list)
    present: bool = True
    info: dict = field(
        default_factory=lambda: {
            "text": "editor",
            "contentDescription": "comment editor",
            "resourceName": "com.xingin.xhs:id/editor",
            "className": "android.widget.EditText",
            "bounds": {"left": 10, "top": 20, "right": 110, "bottom": 70},
            "clickable": True,
            "enabled": True,
            "selected": False,
        }
    )

    def wait(self, exists: bool = True, timeout: float | None = None) -> bool:
        self.calls.append(("wait", exists, timeout))
        return self.present

    def click(self, timeout: float | None = None) -> None:
        self.calls.append(("click", timeout))

    def clear_text(self, timeout: float | None = None) -> None:
        self.calls.append(("clear_text", timeout))

    def set_text(self, text: str, timeout: float | None = None) -> None:
        self.calls.append(("set_text", text, timeout))


@dataclass
class FakeDevice:
    calls: list[tuple] = field(default_factory=list)
    selector: FakeSelector = field(default_factory=FakeSelector)
    info: dict = field(default_factory=lambda: {"screenOn": True, "currentPackageName": "com.xingin.xhs"})

    def __call__(self, **kwargs):
        self.calls.append(("selector", kwargs))
        return self.selector

    def app_current(self):
        return {"package": "com.xingin.xhs", "activity": "NoteDetailActivity"}

    def window_size(self):
        return (720, 1600)

    def dump_hierarchy(self, compressed: bool):
        return '<hierarchy rotation="0" />'

    def screen_on(self):
        self.calls.append(("screen_on",))

    def app_start(self, package, activity=None, wait=False, stop=False):
        self.calls.append(("app_start", package, activity, wait, stop))

    def app_stop(self, package):
        self.calls.append(("app_stop", package))

    def app_wait(self, package, timeout=20.0, front=False):
        self.calls.append(("app_wait", package, timeout, front))
        return 1234

    def press(self, key):
        self.calls.append(("press", key))

    def click(self, x, y):
        self.calls.append(("click", x, y))

    def swipe(self, start_x, start_y, end_x, end_y, duration=None):
        self.calls.append(("swipe", start_x, start_y, end_x, end_y, duration))


def test_adapter_exposes_app_coordinate_key_and_swipe_operations() -> None:
    raw = FakeDevice()
    session = UiautomatorSession("PHONE-001", raw)
    session.wake()
    session.launch_app("com.xingin.xhs", activity="MainActivity", wait=True, stop=False)
    assert session.wait_app("com.xingin.xhs", timeout=3, front=True) is True
    session.press(DeviceKey.BACK)
    session.tap(100, 200)
    session.swipe(100, 1200, 100, 300, duration=0.4)
    session.stop_app("com.xingin.xhs")
    assert ("screen_on",) in raw.calls
    assert ("app_start", "com.xingin.xhs", "MainActivity", True, False) in raw.calls
    assert ("app_wait", "com.xingin.xhs", 3, True) in raw.calls
    assert ("press", "back") in raw.calls
    assert ("click", 100, 200) in raw.calls
    assert ("swipe", 100, 1200, 100, 300, 0.4) in raw.calls
    assert ("app_stop", "com.xingin.xhs") in raw.calls


def test_adapter_maps_ui_query_and_text_operations() -> None:
    raw = FakeDevice()
    session = UiautomatorSession("PHONE-001", raw)
    query = UiQuery(class_name="android.widget.EditText", resource_id="com.xingin.xhs:id/editor", instance=0)
    assert session.wait_element(query, timeout=2) is True
    info = session.element_info(query)
    assert info is not None
    assert info.bounds == (10, 20, 110, 70)
    session.tap_element(query)
    session.clear_element(query)
    session.set_element_text(query, "hello", clear=True)
    selector_calls = [call for call in raw.calls if call[0] == "selector"]
    assert selector_calls[0][1] == {
        "className": "android.widget.EditText",
        "resourceId": "com.xingin.xhs:id/editor",
        "instance": 0,
    }
    assert ("set_text", "hello", 0) in raw.selector.calls


def test_missing_element_raises_before_tap() -> None:
    raw = FakeDevice(selector=FakeSelector(present=False))
    session = UiautomatorSession("PHONE-001", raw)
    try:
        session.tap_element(UiQuery(text="missing"), timeout=0.1)
    except TimeoutError:
        pass
    else:
        raise AssertionError("expected TimeoutError")
    assert not any(call[0] == "click" for call in raw.selector.calls)
