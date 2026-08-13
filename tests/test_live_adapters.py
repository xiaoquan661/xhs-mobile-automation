from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from xhs_mobile.device import DeviceInfo
from xhs_mobile.domain import AccountObservation, AccountProfile, PageKind
from xhs_mobile.infrastructure import XhsAccountAdapter, XhsCommentAdapter
from xhs_mobile.infrastructure.live_ui import LiveUiError


@dataclass
class FakeLiveSession:
    serial: str = "PHONE-001"
    activity: str = "com.xingin.comment.input.ui.NoteCommentActivity"
    xml: str = (
        '<hierarchy rotation="0">'
        '<node text="confirmed comment" class="android.widget.EditText" enabled="true" '
        'bounds="[20,900][700,1100]" />'
        '<node text="" clickable="true" enabled="true" bounds="[560,1120][700,1200]" />'
        '<node text="发送" clickable="false" bounds="[590,1140][670,1180]" />'
        '</hierarchy>'
    )
    taps: list[tuple[int | float, int | float]] = field(default_factory=list)

    def info(self) -> DeviceInfo:
        return DeviceInfo(self.serial, 720, 1600, "com.xingin.xhs", self.activity, True)

    def hierarchy(self) -> str:
        return self.xml

    def tap(self, x: int | float, y: int | float) -> None:
        self.taps.append((x, y))


def comment_adapter() -> XhsCommentAdapter:
    return XhsCommentAdapter(
        read_identity=lambda session: AccountObservation("target", "200"),
        read_note_id=lambda session: "note-1",
        read_comment_count=lambda session: 10,
        observation_timeout=0.01,
        poll_interval=0.001,
    )


def test_comment_adapter_uses_fresh_unique_send_container_once() -> None:
    session = FakeLiveSession()
    adapter = comment_adapter()
    assert adapter.read_editor_text(session) == "confirmed comment"
    assert adapter.count_send_controls(session) == 1

    adapter.tap_send_once(session)
    assert session.taps == [(630, 1160)]


def test_comment_adapter_rejects_ambiguous_send_before_click() -> None:
    session = FakeLiveSession(
        xml=(
            '<hierarchy rotation="0">'
            '<node text="confirmed comment" class="android.widget.EditText" enabled="true" />'
            '<node text="发送" clickable="true" enabled="true" bounds="[10,10][100,80]" />'
            '<node text="发送" clickable="true" enabled="true" bounds="[110,10][200,80]" />'
            '</hierarchy>'
        )
    )
    with pytest.raises(LiveUiError, match="exactly one send control"):
        comment_adapter().tap_send_once(session)
    assert session.taps == []


@dataclass
class FakeAccountSession:
    serial: str = "PHONE-001"
    state: str = "switch"
    taps: list[tuple[int | float, int | float]] = field(default_factory=list)

    def info(self) -> DeviceInfo:
        activity = {
            "switch": "com.xingin.matrix.changeaccount.ChangeAccountActivity",
            "profile": ".index.v2.IndexActivityV2",
        }[self.state]
        return DeviceInfo(self.serial, 720, 1600, "com.xingin.xhs", activity, True)

    def hierarchy(self) -> str:
        if self.state == "profile":
            return (
                '<hierarchy><node text="编辑主页" />'
                '<node text="小红书号：95448568117" />'
                '<node content-desc="头像,学远" /></hierarchy>'
            )
        return (
            '<hierarchy>'
            '<node text="" clickable="true" enabled="true" bounds="[32,445][688,573]" />'
            '<node text="学远" bounds="[176,471][496,503]" />'
            '<node text="小红书号：95448568117" bounds="[176,519][437,547]" />'
            '</hierarchy>'
        )

    def tap(self, x: int | float, y: int | float) -> None:
        self.taps.append((x, y))
        self.state = "profile"

    def press(self, key) -> None:
        self.state = "profile"


def test_account_adapter_selects_exact_account_once_and_waits_for_profile() -> None:
    session = FakeAccountSession()
    adapter = XhsAccountAdapter(page_timeout=0.05, poll_interval=0.001)
    adapter.select_account(session, AccountProfile("ACC03", "学远", "95448568117"))
    assert session.taps == [(360, 509)]
    assert adapter.observe_page(session).page is PageKind.PROFILE


@dataclass
class FakeConsentSession(FakeAccountSession):
    state: str = "switch"

    def info(self) -> DeviceInfo:
        activities = {
            "switch": "com.xingin.matrix.changeaccount.ChangeAccountActivity",
            "consent": "com.xingin.matrix.changeaccount.ChangeAccountActivity",
            "profile": ".index.v2.IndexActivityV2",
        }
        return DeviceInfo(self.serial, 720, 1600, "com.xingin.xhs", activities[self.state], True)

    def hierarchy(self) -> str:
        if self.state == "consent":
            return (
                '<hierarchy><node text="隐私和协议" />'
                '<node text="用户协议" /><node text="隐私政策" />'
                '<node clickable="true" enabled="true" bounds="[100,900][620,1000]" />'
                '<node text="同意" bounds="[320,925][400,975]" /></hierarchy>'
            )
        return super().hierarchy()

    def tap(self, x: int | float, y: int | float) -> None:
        self.taps.append((x, y))
        self.state = "consent" if self.state == "switch" else "profile"


def test_account_adapter_accepts_unique_protocol_once_after_exact_selection() -> None:
    session = FakeConsentSession()
    adapter = XhsAccountAdapter(page_timeout=0.05, poll_interval=0.001)
    adapter.select_account(session, AccountProfile("ACC03", "学远", "95448568117"))
    assert session.state == "profile"
    assert session.taps == [(360, 509), (360, 950)]


def test_account_adapter_does_not_guess_ambiguous_protocol_control() -> None:
    session = FakeConsentSession()
    original = session.hierarchy

    def ambiguous_hierarchy() -> str:
        if session.state != "consent":
            return original()
        return (
            '<hierarchy><node text="隐私和协议" />'
            '<node text="同意" clickable="true" enabled="true" bounds="[50,900][300,1000]" />'
            '<node text="同意" clickable="true" enabled="true" bounds="[420,900][670,1000]" />'
            '</hierarchy>'
        )

    session.hierarchy = ambiguous_hierarchy  # type: ignore[method-assign]
    with pytest.raises(Exception, match="expected one agree control, observed 2"):
        XhsAccountAdapter(page_timeout=0.05, poll_interval=0.001).select_account(
            session,
            AccountProfile("ACC03", "学远", "95448568117"),
        )
    assert session.taps == [(360, 509)]


def test_account_adapter_recognizes_acknowledge_protocol_wording() -> None:
    adapter = XhsAccountAdapter(page_timeout=0.05, poll_interval=0.001)
    document = __import__("xhs_mobile.perception", fromlist=["UiDocument"]).UiDocument.parse(
        '<hierarchy><node text="隐私和协议" />'
        '<node text="我知道了" clickable="true" enabled="true" bounds="[48,1348][672,1444]" />'
        '</hierarchy>'
    )
    assert adapter._require_unique_consent(document).bounds == (48, 1348, 672, 1444)


def test_account_adapter_reads_identity_after_reversible_back_from_switcher() -> None:
    session = FakeAccountSession()
    identity = XhsAccountAdapter(page_timeout=0.05, poll_interval=0.001).read_identity(session)
    assert identity == AccountObservation("学远", "95448568117")
    assert session.taps == []


@dataclass
class FakeDrawerSession:
    serial: str = "PHONE-001"
    state: str = "drawer"
    taps: list[tuple[int | float, int | float]] = field(default_factory=list)

    def info(self) -> DeviceInfo:
        activities = {
            "drawer": ".index.v2.IndexActivityV2",
            "settings": "com.xingin.matrix.setting.SettingActivityV2",
            "switch": "com.xingin.matrix.changeaccount.ChangeAccountActivity",
        }
        return DeviceInfo(self.serial, 720, 1600, "com.xingin.xhs", activities[self.state], True)

    def hierarchy(self) -> str:
        if self.state == "drawer":
            return (
                '<hierarchy><node content-desc="设置" clickable="true" enabled="true" '
                'bounds="[352,1279][516,1424]" /></hierarchy>'
            )
        if self.state == "settings":
            return (
                '<hierarchy><node text="切换账号" bounds="[296,1174][424,1211]" />'
                '<node clickable="true" enabled="true" bounds="[0,1130][720,1250]" /></hierarchy>'
            )
        return '<hierarchy><node text="切换账号" /></hierarchy>'

    def tap(self, x: int | float, y: int | float) -> None:
        self.taps.append((x, y))
        self.state = "settings" if self.state == "drawer" else "switch"

    def swipe(self, *args, **kwargs) -> None:
        raise AssertionError("switch entry is already visible")


def test_account_adapter_resumes_when_profile_drawer_is_already_open() -> None:
    session = FakeDrawerSession()
    XhsAccountAdapter(page_timeout=0.05, poll_interval=0.001).open_account_switcher(session)
    assert session.state == "switch"
    assert len(session.taps) == 2
