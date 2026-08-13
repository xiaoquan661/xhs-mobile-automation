import pytest

from xhs_mobile.actions import LocatorKind
from xhs_mobile.domain import PageKind
from xhs_mobile.pages import page_spec


def test_comment_pages_have_semantic_locators_without_publish_control() -> None:
    detail = page_spec(PageKind.NOTE_DETAIL)
    composer = page_spec(PageKind.COMMENT_COMPOSER)
    assert detail.control("comment_entry").strategy is LocatorKind.TEXT_CONTAINS
    assert composer.control("comment_editor").strategy is LocatorKind.CLASS_NAME
    roles = {control.role for control in composer.controls}
    assert "send" not in roles
    assert "publish" not in roles


def test_dedicated_album_uses_exact_text_locator() -> None:
    album = page_spec(PageKind.ALBUM_LIST).control("automation_album")
    assert album.strategy is LocatorKind.TEXT_EXACT
    assert album.value == "xhscomment"


def test_unsupported_page_has_no_assumed_specification() -> None:
    with pytest.raises(KeyError):
        page_spec(PageKind.RISK_CHALLENGE)
