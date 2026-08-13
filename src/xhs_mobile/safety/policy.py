from __future__ import annotations

from dataclasses import dataclass

from xhs_mobile.domain import PageKind, RiskKind


@dataclass(frozen=True, slots=True)
class SubmissionContext:
    page: PageKind
    risk: RiskKind
    expected_account: str
    observed_account: str
    expected_note_id: str
    observed_note_id: str
    prepared_fingerprint: str
    expected_fingerprint: str


@dataclass(frozen=True, slots=True)
class SubmissionDecision:
    allowed: bool
    reasons: tuple[str, ...]


def evaluate_submission(context: SubmissionContext) -> SubmissionDecision:
    reasons: list[str] = []
    if context.risk is not RiskKind.NONE:
        reasons.append(f"blocked risk state: {context.risk.value}")
    if context.page is not PageKind.COMMENT_COMPOSER:
        reasons.append("comment composer is not active")
    if not context.expected_account or context.expected_account != context.observed_account:
        reasons.append("account identity mismatch")
    if not context.expected_note_id or context.expected_note_id != context.observed_note_id:
        reasons.append("note identity mismatch")
    if not context.prepared_fingerprint or context.prepared_fingerprint != context.expected_fingerprint:
        reasons.append("prepared content fingerprint mismatch")
    return SubmissionDecision(allowed=not reasons, reasons=tuple(reasons))
