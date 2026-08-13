from __future__ import annotations

import hashlib
from dataclasses import dataclass

from xhs_mobile.actions import ActionKind, ActionPlan, Locator, LocatorKind, PlannedAction
from xhs_mobile.domain import PageKind, content_fingerprint, normalize_comment
from xhs_mobile.pages import page_spec


@dataclass(frozen=True)
class PrepareCommentRequest:
    account_ref: str
    note_id: str
    comment_text: str
    image_slot: int | None = None


def build_prepare_comment_plan(request: PrepareCommentRequest) -> ActionPlan:
    account_ref = request.account_ref.strip()
    note_id = request.note_id.strip()
    normalized_comment = normalize_comment(request.comment_text)
    if not account_ref:
        raise ValueError("account_ref must not be blank")
    if not note_id:
        raise ValueError("note_id must not be blank")
    if not normalized_comment:
        raise ValueError("comment_text must not be blank")
    if request.image_slot is not None and not 1 <= request.image_slot <= 9:
        raise ValueError("image_slot must be between 1 and 9")

    fingerprint = content_fingerprint(normalized_comment)
    plan_seed = f"{account_ref}\n{note_id}\n{fingerprint}\n{request.image_slot or ''}"
    plan_id = hashlib.sha256(plan_seed.encode("utf-8")).hexdigest()[:16]
    actions: list[PlannedAction] = []

    def add(
        kind: ActionKind,
        purpose: str,
        locator: Locator | None = None,
        **details: object,
    ) -> None:
        actions.append(
            PlannedAction(
                sequence=len(actions) + 1,
                kind=kind,
                purpose=purpose,
                locator=locator,
                details=dict(details),
            )
        )

    note = page_spec(PageKind.NOTE_DETAIL)
    composer = page_spec(PageKind.COMMENT_COMPOSER)
    picker = page_spec(PageKind.MEDIA_PICKER)
    albums = page_spec(PageKind.ALBUM_LIST)

    add(ActionKind.VERIFY_IDENTITY, "Verify the currently signed-in account", expected_account_ref=account_ref)
    add(
        ActionKind.OPEN_NOTE,
        "Open the requested note",
        Locator("target_note", LocatorKind.STRUCTURAL, "note.by_id"),
        expected_note_id=note_id,
    )
    add(ActionKind.ASSERT_PAGE, "Verify the target note page", expected_page=note.page.value, expected_note_id=note_id)
    add(ActionKind.TAP, "Open the comment composer", note.control("comment_entry"))
    add(ActionKind.ASSERT_PAGE, "Verify the comment composer", expected_page=composer.page.value)
    add(
        ActionKind.ENTER_REDACTED_TEXT,
        "Prepare comment text",
        composer.control("comment_editor"),
        content="<redacted>",
        content_fingerprint=fingerprint,
        character_count=len(normalized_comment),
    )

    if request.image_slot is not None:
        add(ActionKind.TAP, "Open the comment media picker", composer.control("media_button"))
        add(ActionKind.ASSERT_PAGE, "Verify the media picker", expected_page=picker.page.value)
        add(ActionKind.TAP, "Open the album list", picker.control("album_menu"))
        add(ActionKind.ASSERT_PAGE, "Verify the album list", expected_page=albums.page.value)
        add(ActionKind.SELECT_ALBUM, "Select the dedicated automation album", albums.control("automation_album"), album="xhscomment")
        add(
            ActionKind.SELECT_MEDIA_SLOT,
            "Select the requested media slot",
            picker.control("media_grid"),
            image_slot=request.image_slot,
        )
        add(
            ActionKind.VERIFY_MEDIA_SELECTION,
            "Verify the selected media",
            expected_selected_count=1,
            expected_image_slot=request.image_slot,
        )
        add(ActionKind.COMPLETE_MEDIA_SELECTION, "Return to the comment composer", picker.control("media_done"))
        add(ActionKind.ASSERT_PAGE, "Verify the prepared media comment", expected_page=composer.page.value, expected_media_count=1)

    add(
        ActionKind.STOP_FOR_CONFIRMATION,
        "Stop and wait for a person to verify account, note, text, and media",
        content_fingerprint=fingerprint,
        publish_action_available=False,
    )
    return ActionPlan(
        plan_id=plan_id,
        workflow="prepare_comment",
        content_fingerprint=fingerprint,
        actions=tuple(actions),
    )
