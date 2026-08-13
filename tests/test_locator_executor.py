from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from xhs_mobile.actions import (
    ExecutionRequest,
    ExecutionServices,
    ExecutionStatus,
    Locator,
    LocatorKind,
    LocatorResolutionError,
    LocatorResolver,
    PreparationExecutor,
)
from xhs_mobile.device import DeviceInfo, UiQuery
from xhs_mobile.workflows import PrepareCommentRequest, build_prepare_comment_plan


@dataclass
class FakeSession:
    serial: str = "PHONE-001"
    state: str = "unknown"
    operations: list[tuple] = field(default_factory=list)
    entered_text: str = ""

    def info(self) -> DeviceInfo:
        activity = {
            "note": "com.xingin.matrix.notedetail.NoteDetailActivity",
            "composer": "com.xingin.matrix.comment.NoteCommentActivity",
        }.get(self.state, "UnknownActivity")
        return DeviceInfo(self.serial, 720, 1600, "com.xingin.xhs", activity, True)

    def hierarchy(self) -> str:
        if self.state == "note":
            return '<hierarchy><node text="\u8bf4\u70b9\u4ec0\u4e48" /></hierarchy>'
        if self.state == "composer":
            return '<hierarchy><node class="android.widget.EditText" /></hierarchy>'
        return '<hierarchy />'

    def tap_element(self, query: UiQuery, timeout: float = 10.0) -> None:
        self.operations.append(("tap_element", query, timeout))
        if query.text_contains == "\u8bf4\u70b9\u4ec0\u4e48":
            self.state = "composer"

    def set_element_text(self, query: UiQuery, text: str, *, clear: bool = True, timeout: float = 10.0) -> None:
        self.operations.append(("set_element_text", query, clear, timeout))
        self.entered_text = text


def services(session: FakeSession) -> ExecutionServices:
    def open_note(device, note_id: str) -> None:
        device.operations.append(("open_note", note_id))
        device.state = "note"

    return ExecutionServices(
        read_account_ref=lambda device: "ACC02",
        open_note=open_note,
        read_note_id=lambda device: "note-001",
    )


def test_locator_resolver_maps_semantic_and_calibrated_locators() -> None:
    resolver = LocatorResolver({"toolbar.media": UiQuery(description="media")})
    assert resolver.resolve(Locator("entry", LocatorKind.TEXT_CONTAINS, "comment")) == UiQuery(
        text_contains="comment"
    )
    assert resolver.resolve(Locator("media", LocatorKind.STRUCTURAL, "toolbar.media")) == UiQuery(
        description="media"
    )
    assert resolver.resolve(Locator("home", LocatorKind.DESCRIPTION_EXACT, "home")) == UiQuery(
        description="home"
    )
    assert resolver.resolve(Locator("menu", LocatorKind.DESCRIPTION_CONTAINS, "menu")) == UiQuery(
        description_contains="menu"
    )
    with pytest.raises(LocatorResolutionError, match="requires device calibration"):
        resolver.resolve(Locator("unknown", LocatorKind.STRUCTURAL, "unknown.control"))


def test_text_preparation_executes_and_stops_before_publish() -> None:
    text = "prepared but never published"
    plan = build_prepare_comment_plan(PrepareCommentRequest("ACC02", "note-001", text))
    session = FakeSession()
    executor = PreparationExecutor(session, LocatorResolver(), services(session), element_timeout=1)
    report = executor.execute(ExecutionRequest(plan, text, explicit_live_confirmation=True))
    assert report.status is ExecutionStatus.STOPPED_FOR_CONFIRMATION
    assert report.published is False
    assert session.entered_text == text
    assert report.steps[-1].kind.value == "stop_for_confirmation"


def test_preflight_rejects_without_live_confirmation_before_any_operation() -> None:
    text = "comment"
    plan = build_prepare_comment_plan(PrepareCommentRequest("ACC02", "note-001", text))
    session = FakeSession()
    executor = PreparationExecutor(session, LocatorResolver(), services(session))
    with pytest.raises(PermissionError, match="explicit live"):
        executor.execute(ExecutionRequest(plan, text, explicit_live_confirmation=False))
    assert session.operations == []


def test_preflight_rejects_unconfigured_image_locator_before_any_operation() -> None:
    text = "comment with image"
    plan = build_prepare_comment_plan(PrepareCommentRequest("ACC02", "note-001", text, image_slot=1))
    session = FakeSession()
    executor = PreparationExecutor(session, LocatorResolver(), services(session))
    with pytest.raises(LocatorResolutionError, match="requires device calibration"):
        executor.execute(ExecutionRequest(plan, text, explicit_live_confirmation=True))
    assert session.operations == []
