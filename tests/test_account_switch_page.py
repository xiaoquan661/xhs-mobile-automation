import pytest

from xhs_mobile.pages import (
    AccountSwitchPageError,
    extract_switchable_accounts,
    require_exact_switchable_account,
)
from xhs_mobile.perception import UiDocument


def switch_document() -> UiDocument:
    return UiDocument.parse(
        '<hierarchy rotation="0">'
        '<node text="" clickable="false" bounds="[32,187][688,315]" />'
        '<node text="凌琳" clickable="false" bounds="[176,213][496,245]" />'
        '<node text="小红书号：49214027540" clickable="false" bounds="[176,261][438,289]" />'
        '<node text="" clickable="true" enabled="true" bounds="[32,316][688,444]" />'
        '<node text="爱意永不冬眠" clickable="false" bounds="[176,342][496,374]" />'
        '<node text="小红书号：95611443906" clickable="false" bounds="[176,390][437,418]" />'
        '<node text="" clickable="true" enabled="true" bounds="[32,445][688,573]" />'
        '<node text="学远" clickable="false" bounds="[176,471][496,503]" />'
        '<node text="小红书号：95448568117" clickable="false" bounds="[176,519][437,547]" />'
        '</hierarchy>'
    )


def test_extract_switchable_accounts_binds_identity_to_clickable_row() -> None:
    accounts = extract_switchable_accounts(switch_document())
    assert [(item.nickname, item.xhs_id, item.selectable) for item in accounts] == [
        ("凌琳", "49214027540", False),
        ("爱意永不冬眠", "95611443906", True),
        ("学远", "95448568117", True),
    ]
    assert accounts[2].center == (360, 509)


def test_exact_account_requires_both_fields_and_selectable_row() -> None:
    selected = require_exact_switchable_account(
        switch_document(),
        nickname="学远",
        xhs_id="95448568117",
    )
    assert selected.center == (360, 509)

    with pytest.raises(AccountSwitchPageError, match="observed 0"):
        require_exact_switchable_account(
            switch_document(),
            nickname="changed",
            xhs_id="95448568117",
        )
    with pytest.raises(AccountSwitchPageError, match="not selectable"):
        require_exact_switchable_account(
            switch_document(),
            nickname="凌琳",
            xhs_id="49214027540",
        )
