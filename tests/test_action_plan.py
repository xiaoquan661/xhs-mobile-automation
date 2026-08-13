import json

import pytest

from xhs_mobile.actions import ActionKind
from xhs_mobile.workflows import PrepareCommentRequest, build_prepare_comment_plan, content_fingerprint


def request(text: str = "offline planning comment", image_slot: int | None = None) -> PrepareCommentRequest:
    return PrepareCommentRequest(account_ref="ACC02", note_id="note-001", comment_text=text, image_slot=image_slot)


def test_plan_is_redacted_and_has_no_publish_action() -> None:
    source = "secret comment that must not appear in plan output"
    plan = build_prepare_comment_plan(request(source))
    serialized = json.dumps(plan.to_safe_dict(), ensure_ascii=False)
    assert source not in serialized
    assert "<redacted>" in serialized
    assert plan.dry_run is True
    assert plan.executable is False
    assert plan.contains_irreversible_actions is False
    assert plan.publish_action_available is False
    assert plan.actions[-1].kind is ActionKind.STOP_FOR_CONFIRMATION
    assert all("publish" not in action.kind.value and "submit" not in action.kind.value for action in plan.actions)


def test_fingerprint_is_normalized_stable_and_content_sensitive() -> None:
    assert content_fingerprint("hello\r\nworld") == content_fingerprint("hello\nworld")
    assert content_fingerprint("hello") != content_fingerprint("goodbye")


def test_image_plan_has_safe_order_and_stops() -> None:
    plan = build_prepare_comment_plan(request(image_slot=3))
    kinds = [action.kind for action in plan.actions]
    assert kinds.index(ActionKind.SELECT_ALBUM) < kinds.index(ActionKind.SELECT_MEDIA_SLOT)
    assert kinds.index(ActionKind.SELECT_MEDIA_SLOT) < kinds.index(ActionKind.VERIFY_MEDIA_SELECTION)
    assert kinds.index(ActionKind.VERIFY_MEDIA_SELECTION) < kinds.index(ActionKind.COMPLETE_MEDIA_SELECTION)
    assert kinds[-1] is ActionKind.STOP_FOR_CONFIRMATION


@pytest.mark.parametrize("slot", [0, 10, -1])
def test_invalid_image_slot_is_rejected(slot: int) -> None:
    with pytest.raises(ValueError, match="image_slot"):
        build_prepare_comment_plan(request(image_slot=slot))


@pytest.mark.parametrize(
    ("account", "note_id", "comment_text"),
    [("", "note", "text"), ("ACC02", "", "text"), ("ACC02", "note", "  \r\n")],
)
def test_blank_required_input_is_rejected(account: str, note_id: str, comment_text: str) -> None:
    with pytest.raises(ValueError):
        build_prepare_comment_plan(PrepareCommentRequest(account, note_id, comment_text))
