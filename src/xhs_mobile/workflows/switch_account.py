from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import (
    AccountObservation,
    AccountProfile,
    AccountRegistry,
    OperationKind,
    OperationResult,
    OperationStatus,
    PageKind,
)
from xhs_mobile.pages import PageObservation
from xhs_mobile.safety import AccountVerificationLease, evaluate_account_identity

PageObserver = Callable[[DeviceSession], PageObservation]
IdentityReader = Callable[[DeviceSession], AccountObservation]
AccountSwitcherNavigator = Callable[[DeviceSession], None]
AccountSelector = Callable[[DeviceSession, AccountProfile], None]


class AccountSwitchNavigationError(RuntimeError):
    """A reversible navigation step failed before an account was selected."""


class AccountSelectionUncertain(RuntimeError):
    """The account row was clicked once, but its outcome could not be established."""


@dataclass(frozen=True, slots=True)
class SwitchAccountRequest:
    target_account_ref: str
    explicit_confirmation: bool


@dataclass(frozen=True, slots=True)
class SwitchAccountServices:
    observe_page: PageObserver
    read_identity: IdentityReader
    open_account_switcher: AccountSwitcherNavigator
    select_account: AccountSelector


class SwitchAccountWorkflow:
    """Switch exactly once and require nickname plus XHS ID as the postcondition."""

    def __init__(
        self,
        session: DeviceSession,
        registry: AccountRegistry,
        services: SwitchAccountServices,
        *,
        account_lease: AccountVerificationLease | None = None,
    ) -> None:
        self._session = session
        self._registry = registry
        self._services = services
        self._account_lease = account_lease

    def execute(self, request: SwitchAccountRequest) -> OperationResult:
        target = self._registry.get(request.target_account_ref)
        initial_page = self._services.observe_page(self._session)
        if initial_page.blocked:
            self._invalidate_account_lease(f"blocked risk state: {initial_page.risk.value}")
            return self._blocked(f"blocked risk state: {initial_page.risk.value}")

        initial_identity = self._services.read_identity(self._session)
        initial_decision = evaluate_account_identity(target, initial_identity)
        if initial_decision.allowed:
            if self._account_lease is not None:
                self._account_lease.attest(self._session, target, initial_identity)
            return OperationResult(
                operation=OperationKind.SWITCH_ACCOUNT,
                status=OperationStatus.VERIFIED_SUCCESS,
                action_attempted=False,
                reasons=("target account is already active",),
            )
        if not request.explicit_confirmation:
            return self._blocked("explicit account-switch confirmation is missing")

        self._invalidate_account_lease("account switch started")
        try:
            self._services.open_account_switcher(self._session)
        except AccountSwitchNavigationError as exc:
            return self._blocked(str(exc))
        switcher_page = self._services.observe_page(self._session)
        if switcher_page.blocked:
            return self._blocked(f"blocked risk state: {switcher_page.risk.value}")
        if switcher_page.page is not PageKind.ACCOUNT_SWITCH:
            return self._blocked(
                f"account switch page mismatch: observed {switcher_page.page.value}"
            )

        try:
            self._services.select_account(self._session, target)
        except AccountSwitchNavigationError as exc:
            return self._blocked(str(exc))
        except AccountSelectionUncertain as exc:
            return OperationResult(
                operation=OperationKind.SWITCH_ACCOUNT,
                status=OperationStatus.UNCERTAIN,
                action_attempted=True,
                reasons=(str(exc),),
            )
        final_page = self._services.observe_page(self._session)
        if final_page.blocked:
            self._invalidate_account_lease(f"risk after account selection: {final_page.risk.value}")
            return OperationResult(
                operation=OperationKind.SWITCH_ACCOUNT,
                status=OperationStatus.UNCERTAIN,
                action_attempted=True,
                reasons=(f"risk appeared after account selection: {final_page.risk.value}",),
            )

        observed = self._services.read_identity(self._session)
        identity = evaluate_account_identity(target, observed)
        if identity.allowed:
            if self._account_lease is not None:
                self._account_lease.attest(self._session, target, observed)
            return OperationResult(
                operation=OperationKind.SWITCH_ACCOUNT,
                status=OperationStatus.VERIFIED_SUCCESS,
                action_attempted=True,
            )
        if observed.nickname.strip() and observed.xhs_id.strip():
            return OperationResult(
                operation=OperationKind.SWITCH_ACCOUNT,
                status=OperationStatus.VERIFIED_FAILURE,
                action_attempted=True,
                reasons=identity.reasons,
            )
        return OperationResult(
            operation=OperationKind.SWITCH_ACCOUNT,
            status=OperationStatus.UNCERTAIN,
            action_attempted=True,
            reasons=("account selection occurred but final identity is incomplete",),
        )

    def _invalidate_account_lease(self, reason: str) -> None:
        if self._account_lease is not None:
            self._account_lease.invalidate(reason)

    @staticmethod
    def _blocked(reason: str) -> OperationResult:
        return OperationResult(
            operation=OperationKind.SWITCH_ACCOUNT,
            status=OperationStatus.BLOCKED,
            action_attempted=False,
            reasons=(reason,),
        )
