from __future__ import annotations

from dataclasses import dataclass

from xhs_mobile.actions.models import Locator, LocatorKind
from xhs_mobile.domain import PageKind


@dataclass(frozen=True)
class PageSpec:
    page: PageKind
    activities: tuple[str, ...]
    recognition_signals: tuple[Locator, ...]
    controls: tuple[Locator, ...]

    def control(self, role: str) -> Locator:
        matches = tuple(item for item in self.controls if item.role == role)
        if len(matches) != 1:
            raise KeyError(f"expected exactly one control for role: {role}")
        return matches[0]


PAGE_SPECS: dict[PageKind, PageSpec] = {
    PageKind.HOME: PageSpec(
        page=PageKind.HOME,
        activities=("IndexActivityV2",),
        recognition_signals=(
            Locator("home_tab", LocatorKind.DESCRIPTION_EXACT, "首页", "bottom"),
        ),
        controls=(),
    ),
    PageKind.PROFILE: PageSpec(
        page=PageKind.PROFILE,
        activities=("UserPageActivity",),
        recognition_signals=(
            Locator("profile_followers", LocatorKind.TEXT_CONTAINS, "\u7c89\u4e1d"),
            Locator("profile_notes", LocatorKind.TEXT_CONTAINS, "\u7b14\u8bb0"),
        ),
        controls=(),
    ),
    PageKind.NOTE_DETAIL: PageSpec(
        page=PageKind.NOTE_DETAIL,
        activities=("DetailFeedActivity", "NoteDetailActivity"),
        recognition_signals=(
            Locator("comment_entry_signal", LocatorKind.TEXT_CONTAINS, "\u8bf4\u70b9\u4ec0\u4e48", "bottom"),
        ),
        controls=(
            Locator("comment_entry", LocatorKind.TEXT_CONTAINS, "\u8bf4\u70b9\u4ec0\u4e48", "bottom"),
        ),
    ),
    PageKind.COMMENT_COMPOSER: PageSpec(
        page=PageKind.COMMENT_COMPOSER,
        activities=("NoteCommentActivity",),
        recognition_signals=(
            Locator("comment_editor_signal", LocatorKind.CLASS_NAME, "android.widget.EditText", "bottom"),
        ),
        controls=(
            Locator("comment_editor", LocatorKind.CLASS_NAME, "android.widget.EditText", "bottom"),
            Locator("media_button", LocatorKind.STRUCTURAL, "comment_toolbar.media", "bottom"),
        ),
    ),
    PageKind.MEDIA_PICKER: PageSpec(
        page=PageKind.MEDIA_PICKER,
        activities=("MaterialSelectActivity",),
        recognition_signals=(
            Locator("picker_grid", LocatorKind.STRUCTURAL, "media_picker.grid"),
        ),
        controls=(
            Locator("album_menu", LocatorKind.STRUCTURAL, "media_picker.album_menu", "top"),
            Locator("media_grid", LocatorKind.STRUCTURAL, "media_picker.grid"),
            Locator("media_done", LocatorKind.STRUCTURAL, "media_picker.done", "top_right"),
        ),
    ),
    PageKind.ALBUM_LIST: PageSpec(
        page=PageKind.ALBUM_LIST,
        activities=("MaterialSelectActivity",),
        recognition_signals=(
            Locator("album_list", LocatorKind.STRUCTURAL, "media_picker.album_list"),
        ),
        controls=(
            Locator("automation_album", LocatorKind.TEXT_EXACT, "xhscomment"),
        ),
    ),
    PageKind.SETTINGS: PageSpec(
        page=PageKind.SETTINGS,
        activities=("SettingActivityV2",),
        recognition_signals=(
            Locator("settings_title", LocatorKind.TEXT_EXACT, "设置", "top"),
        ),
        controls=(
            Locator("account_switch_entry", LocatorKind.TEXT_EXACT, "切换账号", "bottom"),
        ),
    ),
    PageKind.ACCOUNT_SWITCH: PageSpec(
        page=PageKind.ACCOUNT_SWITCH,
        activities=("ChangeAccountActivity",),
        recognition_signals=(
            Locator("account_switch_title", LocatorKind.TEXT_EXACT, "切换账号", "top"),
        ),
        controls=(),
    ),
}


def page_spec(page: PageKind) -> PageSpec:
    try:
        return PAGE_SPECS[page]
    except KeyError as exc:
        raise KeyError(f"no page specification for: {page.value}") from exc
