from xhs_mobile.domain import PageKind, RiskKind
from xhs_mobile.pages import detect_page
from xhs_mobile.perception import UiDocument


def document(*labels: str) -> UiDocument:
    nodes = "".join(
        f'<node text="{label}" content-desc="" resource-id="" class="android.widget.TextView" '
        f'bounds="[0,{index * 50}][100,{index * 50 + 40}]" />'
        for index, label in enumerate(labels)
    )
    return UiDocument.parse(f'<hierarchy rotation="0">{nodes}</hierarchy>')


def test_activity_is_used_for_stable_page_identity() -> None:
    observation = detect_page("com.xingin.comment.input.ui.NoteCommentActivity", document("任意输入内容", "发送"))
    assert observation.page is PageKind.COMMENT_COMPOSER
    assert observation.risk is RiskKind.NONE


def test_risk_signal_overrides_activity() -> None:
    observation = detect_page("com.xingin.matrix.notedetail.NoteDetailActivity", document("操作频繁"))
    assert observation.page is PageKind.RISK_CHALLENGE
    assert observation.risk is RiskKind.RATE_LIMITED
    assert observation.blocked is True


def test_material_picker_distinguishes_grid_and_album_overlay() -> None:
    activity = "com.xingin.capa.material.select.core.MaterialSelectActivity"
    grid = detect_page(activity, document("预览", "完成", "照片"))
    overlay = detect_page(activity, document("全部", "xhscomment", "Camera"))
    assert grid.page is PageKind.MEDIA_PICKER
    assert overlay.page is PageKind.ALBUM_LIST


def test_verified_activity_names_are_recognized() -> None:
    cases = {
        "com.xingin.xhs.index.v2.IndexActivityV2": PageKind.HOME,
        "com.xingin.matrix.detail.activity.DetailFeedActivity": PageKind.NOTE_DETAIL,
        "com.xingin.setting.activity.SettingActivityV2": PageKind.SETTINGS,
        "com.xingin.login.activity.ChangeAccountActivity": PageKind.ACCOUNT_SWITCH,
    }
    for activity, expected_page in cases.items():
        observation = detect_page(activity, document())
        assert observation.page is expected_page
        assert observation.risk is RiskKind.NONE


def test_risk_intercept_activity_blocks_without_text_signal() -> None:
    observation = detect_page("com.xingin.login.risk.RiskInterceptActivity", document())
    assert observation.page is PageKind.RISK_CHALLENGE
    assert observation.risk is RiskKind.VERIFICATION
    assert observation.blocked is True


def test_profile_signals_override_shared_index_activity() -> None:
    observation = detect_page(
        "com.xingin.xhs.index.v2.IndexActivityV2",
        document("编辑主页", "小红书号：95448568117"),
    )
    assert observation.page is PageKind.PROFILE
    assert observation.risk is RiskKind.NONE


def test_collapsed_profile_structure_overrides_shared_index_activity() -> None:
    observation = detect_page(
        "com.xingin.xhs.index.v2.IndexActivityV2",
        document("个人页头图", "收藏", "赞过", "分享"),
    )
    assert observation.page is PageKind.PROFILE
    assert observation.risk is RiskKind.NONE
