from __future__ import annotations

from dataclasses import dataclass

from xhs_mobile.domain import PageKind, RiskKind
from xhs_mobile.perception import UiDocument


@dataclass(frozen=True, slots=True)
class PageObservation:
    page: PageKind
    risk: RiskKind
    signals: tuple[str, ...]

    @property
    def blocked(self) -> bool:
        return self.risk is not RiskKind.NONE


def _signals(document: UiDocument, words: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(word for word in words if document.contains(word))


def detect_page(activity: str, document: UiDocument) -> PageObservation:
    normalized = activity.lower()
    if "riskinterceptactivity" in normalized:
        return PageObservation(PageKind.RISK_CHALLENGE, RiskKind.VERIFICATION, ("risk_activity",))
    verification = _signals(document, ("安全验证", "请完成验证", "验证码", "滑块"))
    if verification:
        return PageObservation(PageKind.RISK_CHALLENGE, RiskKind.VERIFICATION, verification)
    if document.contains("操作频繁") or document.contains("访问过于频繁"):
        return PageObservation(PageKind.RISK_CHALLENGE, RiskKind.RATE_LIMITED, ("操作频繁",))
    if document.contains("账号异常"):
        return PageObservation(PageKind.RISK_CHALLENGE, RiskKind.ACCOUNT_ABNORMAL, ("账号异常",))
    if document.contains("隐私和协议") or (document.contains("用户协议") and document.contains("隐私政策")):
        return PageObservation(PageKind.FIRST_USE_CONSENT, RiskKind.FIRST_USE_CONSENT, ("协议",))
    if document.contains("手机号登录") or document.contains("验证码登录"):
        return PageObservation(PageKind.LOGIN, RiskKind.LOGIN_REQUIRED, ("登录",))

    if "changeaccountactivity" in normalized:
        return PageObservation(PageKind.ACCOUNT_SWITCH, RiskKind.NONE, ("activity",))
    if "settingactivityv2" in normalized:
        return PageObservation(PageKind.SETTINGS, RiskKind.NONE, ("activity",))
    if "notecommentactivity" in normalized:
        return PageObservation(PageKind.COMMENT_COMPOSER, RiskKind.NONE, ("activity",))
    if "detailfeedactivity" in normalized or "notedetailactivity" in normalized:
        return PageObservation(PageKind.NOTE_DETAIL, RiskKind.NONE, ("activity",))
    # Profile is a tab inside IndexActivityV2, so its structural signals must
    # override the generic index activity classification.
    profile_structure = (
        document.contains("个人页头图")
        or document.contains("小组件浏览记录")
        or (
            document.contains("收藏")
            and document.contains("赞过")
            and document.contains("分享")
        )
    )
    if (document.contains("编辑主页") and document.contains("小红书号")) or profile_structure:
        return PageObservation(PageKind.PROFILE, RiskKind.NONE, ("编辑主页", "小红书号"))
    if "indexactivityv2" in normalized:
        return PageObservation(PageKind.HOME, RiskKind.NONE, ("activity",))
    if "materialselectactivity" in normalized:
        if document.contains("预览") and document.contains("完成"):
            return PageObservation(PageKind.MEDIA_PICKER, RiskKind.NONE, ("activity", "素材网格"))
        return PageObservation(PageKind.ALBUM_LIST, RiskKind.NONE, ("activity", "相册列表"))
    return PageObservation(PageKind.UNKNOWN, RiskKind.NONE, ())
