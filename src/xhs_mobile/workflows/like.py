from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import (
    AccountObservation,
    AccountRegistry,
    LikeObservation,
    OperationKind,
    OperationResult,
    OperationStatus,
    PageKind,
)
from xhs_mobile.pages import PageObservation
from xhs_mobile.safety import AccountVerificationLease, evaluate_account_identity


@dataclass(frozen=True, slots=True)
class LikeRequest:
    account_ref: str
    note_id: str


@dataclass(frozen=True, slots=True)
class LikeServices:
    observe_page: Callable[[DeviceSession], PageObservation]
    read_identity: Callable[[DeviceSession], AccountObservation]
    read_note_id: Callable[[DeviceSession], str]
    read_like: Callable[[DeviceSession], LikeObservation]
    tap_like_once: Callable[[DeviceSession], None]


class LikeWorkflow:
    def __init__(
        self,
        session: DeviceSession,
        registry: AccountRegistry,
        services: LikeServices,
        *,
        account_lease: AccountVerificationLease | None = None,
    ) -> None:
        self._session = session
        self._registry = registry
        self._services = services
        self._account_lease = account_lease

    def execute(self, request: LikeRequest) -> OperationResult:
        target_account = self._registry.get(request.account_ref)
        page = self._services.observe_page(self._session)
        preflight_reason = self._preflight_reason(request, page, target_account)
        if preflight_reason:
            return self._blocked(preflight_reason)

        baseline = self._services.read_like(self._session)
        if baseline.selected is True:
            return OperationResult(
                operation=OperationKind.LIKE,
                status=OperationStatus.VERIFIED_SUCCESS,
                action_attempted=False,
                reasons=("note is already liked",),
            )
        if baseline.selected is None and baseline.count is None:
            return self._blocked("like state has no verifiable baseline")

        self._services.tap_like_once(self._session)
        final_page = self._services.observe_page(self._session)
        if final_page.blocked:
            self._invalidate_account_lease(f"risk after like click: {final_page.risk.value}")
            return self._uncertain(f"risk appeared after like click: {final_page.risk.value}")
        if final_page.page is not PageKind.NOTE_DETAIL:
            return self._uncertain(f"page changed after like click: {final_page.page.value}")
        if self._services.read_note_id(self._session).strip() != request.note_id.strip():
            return self._uncertain("note identity changed after like click")

        observed = self._services.read_like(self._session)
        if observed.confirms_like_after(baseline):
            return OperationResult(OperationKind.LIKE, OperationStatus.VERIFIED_SUCCESS, True)
        if observed.confirms_no_change_after(baseline):
            return OperationResult(
                OperationKind.LIKE,
                OperationStatus.VERIFIED_FAILURE,
                True,
                ("like state and count did not change",),
            )
        return self._uncertain("like click occurred but the final state is inconclusive")

    def _preflight_reason(self, request: LikeRequest, page: PageObservation, target_account) -> str | None:
        if page.blocked:
            self._invalidate_account_lease(f"blocked risk state: {page.risk.value}")
            return f"blocked risk state: {page.risk.value}"
        if page.page is not PageKind.NOTE_DETAIL:
            return f"note detail page is not active: {page.page.value}"
        identity = (
            self._account_lease.verify(self._session, target_account)
            if self._account_lease is not None
            else evaluate_account_identity(target_account, self._services.read_identity(self._session))
        )
        if not identity.allowed:
            return "; ".join(identity.reasons)
        if self._services.read_note_id(self._session).strip() != request.note_id.strip() or not request.note_id.strip():
            return "note identity mismatch"
        return None

    def _invalidate_account_lease(self, reason: str) -> None:
        if self._account_lease is not None:
            self._account_lease.invalidate(reason)

    @staticmethod
    def _blocked(reason: str) -> OperationResult:
        return OperationResult(OperationKind.LIKE, OperationStatus.BLOCKED, False, (reason,))

    @staticmethod
    def _uncertain(reason: str) -> OperationResult:
        return OperationResult(OperationKind.LIKE, OperationStatus.UNCERTAIN, True, (reason,))
