from __future__ import annotations

from time import monotonic, sleep

from xhs_mobile.device import DeviceKey, DeviceSession
from xhs_mobile.domain import AccountObservation, AccountProfile, PageKind
from xhs_mobile.pages import (
    PageObservation,
    extract_profile_identity,
    require_exact_switchable_account,
)
from xhs_mobile.workflows import (
    AccountSelectionUncertain,
    AccountSwitchNavigationError,
    SwitchAccountServices,
)

from .live_ui import (
    LiveUiError,
    LiveUiRiskError,
    LiveUiTimeoutError,
    capture_snapshot,
    clickable_targets_for_label,
    node_center,
    require_unique_clickable_label,
    wait_for_page,
)


class XhsAccountAdapter:
    """Production UIAutomator2-neutral services for account identity and switching."""

    def __init__(self, *, page_timeout: float = 10.0, poll_interval: float = 0.5) -> None:
        if page_timeout <= 0:
            raise ValueError("page_timeout must be positive")
        if poll_interval <= 0:
            raise ValueError("poll_interval must be positive")
        self._page_timeout = page_timeout
        self._poll_interval = poll_interval

    def services(self) -> SwitchAccountServices:
        return SwitchAccountServices(
            observe_page=self.observe_page,
            read_identity=self.read_identity,
            open_account_switcher=self.open_account_switcher,
            select_account=self.select_account,
        )

    @staticmethod
    def observe_page(session: DeviceSession) -> PageObservation:
        return capture_snapshot(session).page

    def read_identity(self, session: DeviceSession) -> AccountObservation:
        snapshot = self._navigate_to_profile(session)
        deadline = monotonic() + self._page_timeout
        restored_header = False
        while True:
            try:
                return extract_profile_identity(snapshot.document)
            except RuntimeError:
                if monotonic() >= deadline:
                    raise AccountSwitchNavigationError("profile identity did not become complete") from None
                if not restored_header:
                    info = session.info()
                    try:
                        session.swipe(
                            info.width / 2,
                            info.height * 0.35,
                            info.width / 2,
                            info.height * 0.75,
                            duration=0.4,
                        )
                    except Exception as exc:
                        raise AccountSwitchNavigationError("could not restore the profile identity header") from exc
                    restored_header = True
                sleep(self._poll_interval)
                snapshot = capture_snapshot(session)
                if snapshot.page.blocked:
                    raise AccountSwitchNavigationError(
                        f"blocked risk state: {snapshot.page.risk.value}"
                    ) from None

    def open_account_switcher(self, session: DeviceSession) -> None:
        try:
            snapshot = capture_snapshot(session)
            settings = self._optional_unique_clickable_label(
                snapshot.document,
                "设置",
                use_description=True,
            )
            if settings is None:
                profile = self._navigate_to_profile(session)
                menu = require_unique_clickable_label(profile.document, "菜单", use_description=True)
                session.tap(*node_center(menu))
                settings = self._wait_for_clickable_label(session, "设置", use_description=True)
            session.tap(*node_center(settings))
            wait_for_page(
                session,
                PageKind.SETTINGS,
                timeout=self._page_timeout,
                poll_interval=self._poll_interval,
            )

            switch_entry = self._find_settings_entry(session, "切换账号")
            session.tap(*node_center(switch_entry))
            wait_for_page(
                session,
                PageKind.ACCOUNT_SWITCH,
                timeout=self._page_timeout,
                poll_interval=self._poll_interval,
                stable_reads=2,
            )
        except (LiveUiError, RuntimeError) as exc:
            if isinstance(exc, AccountSwitchNavigationError):
                raise
            raise AccountSwitchNavigationError(str(exc)) from exc

    def select_account(self, session: DeviceSession, target: AccountProfile) -> None:
        try:
            snapshot = wait_for_page(
                session,
                PageKind.ACCOUNT_SWITCH,
                timeout=self._page_timeout,
                poll_interval=self._poll_interval,
            )
            candidate = require_exact_switchable_account(
                snapshot.document,
                nickname=target.expected_nickname,
                xhs_id=target.expected_xhs_id,
            )
        except (LiveUiError, RuntimeError) as exc:
            raise AccountSwitchNavigationError(str(exc)) from exc

        # This is the single irreversible click. Nothing below may select again.
        session.tap(*candidate.center)
        self._wait_after_account_selection(session)

    def _wait_after_account_selection(self, session: DeviceSession) -> None:
        """Wait for the selected account and accept its one-time protocol once.

        This method is reachable only after ``SwitchAccountWorkflow`` has checked
        the request's exact account-switch approval and selected one exact target.
        Other blocked states remain blocked and are never interacted with.
        """

        deadline = monotonic() + self._page_timeout
        profile_reads = 0
        consent_clicked = False
        while True:
            snapshot = capture_snapshot(session)
            if snapshot.page.page is PageKind.PROFILE and not snapshot.page.blocked:
                profile_reads += 1
                if profile_reads >= 2:
                    return
            else:
                profile_reads = 0

            if snapshot.page.page is PageKind.FIRST_USE_CONSENT:
                if not consent_clicked:
                    consent = self._require_unique_consent(snapshot.document)
                    session.tap(*node_center(consent))
                    consent_clicked = True
            elif snapshot.page.blocked:
                # The workflow will take a fresh observation and return UNCERTAIN.
                return

            if monotonic() >= deadline:
                detail = " after accepting the account protocol" if consent_clicked else ""
                raise AccountSelectionUncertain(
                    f"account was selected once but the profile page did not become stable{detail}"
                )
            sleep(self._poll_interval)

    @staticmethod
    def _require_unique_consent(document):
        targets = []
        for label in ("同意", "同意并继续", "我知道了"):
            targets.extend(clickable_targets_for_label(document, label))
        unique = {target.bounds: target for target in targets if target.bounds is not None}
        if len(unique) != 1:
            raise AccountSelectionUncertain(
                f"account protocol appeared but expected one agree control, observed {len(unique)}"
            )
        return next(iter(unique.values()))

    def _navigate_to_profile(self, session: DeviceSession):
        snapshot = capture_snapshot(session)
        if snapshot.page.blocked:
            raise AccountSwitchNavigationError(f"blocked risk state: {snapshot.page.risk.value}")
        if snapshot.page.page is PageKind.PROFILE:
            return snapshot
        if snapshot.page.page in {PageKind.ACCOUNT_SWITCH, PageKind.SETTINGS}:
            snapshot = self._back_to_profile(session, snapshot.page.page)
            if snapshot.page.page is PageKind.PROFILE:
                return snapshot
        if snapshot.page.page is not PageKind.HOME:
            raise AccountSwitchNavigationError(
                f"cannot navigate to profile from page: {snapshot.page.page.value}"
            )

        profile_tab = self._wait_for_clickable_label(session, "我", use_description=True)
        session.tap(*node_center(profile_tab))
        try:
            return wait_for_page(
                session,
                PageKind.PROFILE,
                timeout=self._page_timeout,
                poll_interval=self._poll_interval,
                stable_reads=2,
            )
        except (LiveUiError, RuntimeError) as exc:
            raise AccountSwitchNavigationError(str(exc)) from exc

    def _back_to_profile(self, session: DeviceSession, starting_page: PageKind):
        snapshot = capture_snapshot(session)
        for _ in range(2 if starting_page is PageKind.ACCOUNT_SWITCH else 1):
            session.press(DeviceKey.BACK)
            deadline = monotonic() + self._page_timeout
            previous = snapshot.page.page
            while True:
                sleep(self._poll_interval)
                snapshot = capture_snapshot(session)
                if snapshot.page.blocked:
                    raise AccountSwitchNavigationError(
                        f"blocked risk state: {snapshot.page.risk.value}"
                    )
                if snapshot.page.page is not previous:
                    break
                if monotonic() >= deadline:
                    raise AccountSwitchNavigationError(
                        f"back navigation did not leave page: {previous.value}"
                    )
            if snapshot.page.page is PageKind.PROFILE:
                return snapshot
            if snapshot.page.page not in {PageKind.SETTINGS, PageKind.HOME}:
                raise AccountSwitchNavigationError(
                    f"back navigation reached unexpected page: {snapshot.page.page.value}"
                )
        return snapshot

    def _find_settings_entry(self, session: DeviceSession, text: str):
        deadline = monotonic() + self._page_timeout
        while True:
            snapshot = capture_snapshot(session)
            if snapshot.page.blocked:
                raise LiveUiRiskError(f"blocked risk state: {snapshot.page.risk.value}")
            if snapshot.page.page is not PageKind.SETTINGS:
                raise LiveUiError(f"settings page changed to: {snapshot.page.page.value}")
            try:
                return require_unique_clickable_label(snapshot.document, text)
            except LiveUiError:
                if monotonic() >= deadline:
                    raise LiveUiTimeoutError(f"settings entry did not become visible: {text!r}") from None
                info = session.info()
                session.swipe(info.width / 2, info.height * 0.80, info.width / 2, info.height * 0.35, duration=0.4)
                sleep(self._poll_interval)

    def _wait_for_clickable_label(self, session: DeviceSession, value: str, *, use_description: bool = False):
        deadline = monotonic() + self._page_timeout
        while True:
            snapshot = capture_snapshot(session)
            if snapshot.page.blocked:
                raise LiveUiRiskError(f"blocked risk state: {snapshot.page.risk.value}")
            try:
                return require_unique_clickable_label(
                    snapshot.document,
                    value,
                    use_description=use_description,
                )
            except LiveUiError:
                if monotonic() >= deadline:
                    raise LiveUiTimeoutError(f"clickable label did not become visible: {value!r}") from None
                sleep(self._poll_interval)

    @staticmethod
    def _optional_unique_clickable_label(document, value: str, *, use_description: bool = False):
        try:
            return require_unique_clickable_label(
                document,
                value,
                use_description=use_description,
            )
        except LiveUiError:
            return None
