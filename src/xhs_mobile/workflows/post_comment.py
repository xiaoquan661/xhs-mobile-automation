from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import (
    AccountObservation,
    AccountRegistry,
    CommentSubmissionObservation,
    OperationKind,
    OperationResult,
    OperationStatus,
    PageKind,
    content_fingerprint,
    normalize_comment,
)
from xhs_mobile.pages import PageObservation
from xhs_mobile.safety import AccountVerificationLease, evaluate_account_identity


@dataclass(frozen=True, slots=True)
class PostCommentRequest:
    account_ref: str
    note_id: str
    comment_text: str
    expected_fingerprint: str


@dataclass(frozen=True, slots=True)
class PostCommentServices:
    observe_page: Callable[[DeviceSession], PageObservation]
    read_identity: Callable[[DeviceSession], AccountObservation]
    read_note_id: Callable[[DeviceSession], str]
    read_editor_text: Callable[[DeviceSession], str]
    count_send_controls: Callable[[DeviceSession], int]
    read_comment_count: Callable[[DeviceSession], int | None]
    tap_send_once: Callable[[DeviceSession], None]
    observe_submission: Callable[[DeviceSession], CommentSubmissionObservation]


class PostCommentWorkflow:
    """Perform the irreversible send click at most once."""

    def __init__(
        self,
        session: DeviceSession,
        registry: AccountRegistry,
        services: PostCommentServices,
        *,
        account_lease: AccountVerificationLease | None = None,
    ) -> None:
        self._session = session
        self._registry = registry
        self._services = services
        self._account_lease = account_lease

    def execute(self, request: PostCommentRequest) -> OperationResult:
        normalized = normalize_comment(request.comment_text)
        fingerprint = content_fingerprint(normalized)
        preflight_reason = self._preflight_reason(request, normalized, fingerprint)
        if preflight_reason:
            return self._blocked(preflight_reason)

        baseline_count = self._services.read_comment_count(self._session)
        self._services.tap_send_once(self._session)
        final_page = self._services.observe_page(self._session)
        if final_page.blocked:
            self._invalidate_account_lease(f"risk after send click: {final_page.risk.value}")
            return self._uncertain(f"risk appeared after send click: {final_page.risk.value}")

        outcome = self._services.observe_submission(self._session)
        observed_page = self._services.observe_page(self._session)
        if observed_page.blocked:
            self._invalidate_account_lease(f"risk while observing comment result: {observed_page.risk.value}")
            return self._uncertain(f"risk appeared while observing comment result: {observed_page.risk.value}")
        count_increased = (
            baseline_count is not None
            and outcome.comment_count is not None
            and outcome.comment_count == baseline_count + 1
        )
        if outcome.comment_visible or count_increased:
            return OperationResult(OperationKind.POST_COMMENT, OperationStatus.VERIFIED_SUCCESS, True)
        if outcome.failure_signal:
            return OperationResult(
                OperationKind.POST_COMMENT,
                OperationStatus.VERIFIED_FAILURE,
                True,
                (outcome.failure_signal,),
            )
        return self._uncertain("send was clicked once but no deterministic result was observed")

    def _preflight_reason(self, request: PostCommentRequest, normalized: str, fingerprint: str) -> str | None:
        if not normalized:
            return "comment text must not be blank"
        page = self._services.observe_page(self._session)
        if page.blocked:
            self._invalidate_account_lease(f"blocked risk state: {page.risk.value}")
            return f"blocked risk state: {page.risk.value}"
        if page.page is not PageKind.COMMENT_COMPOSER:
            return f"comment composer is not active: {page.page.value}"
        target_account = self._registry.get(request.account_ref)
        identity = (
            self._account_lease.verify(self._session, target_account)
            if self._account_lease is not None
            else evaluate_account_identity(target_account, self._services.read_identity(self._session))
        )
        if not identity.allowed:
            return "; ".join(identity.reasons)
        if self._services.read_note_id(self._session).strip() != request.note_id.strip() or not request.note_id.strip():
            return "note identity mismatch"
        if fingerprint != request.expected_fingerprint:
            return "expected comment fingerprint mismatch"
        if normalize_comment(self._services.read_editor_text(self._session)) != normalized:
            return "comment editor text mismatch"
        if self._services.count_send_controls(self._session) != 1:
            return "expected exactly one send control"
        return None

    def _invalidate_account_lease(self, reason: str) -> None:
        if self._account_lease is not None:
            self._account_lease.invalidate(reason)

    @staticmethod
    def _blocked(reason: str) -> OperationResult:
        return OperationResult(OperationKind.POST_COMMENT, OperationStatus.BLOCKED, False, (reason,))

    @staticmethod
    def _uncertain(reason: str) -> OperationResult:
        return OperationResult(OperationKind.POST_COMMENT, OperationStatus.UNCERTAIN, True, (reason,))
