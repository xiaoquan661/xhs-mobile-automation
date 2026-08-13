from __future__ import annotations

from dataclasses import dataclass

from xhs_mobile.domain import AccountObservation, AccountProfile


@dataclass(frozen=True, slots=True)
class IdentityDecision:
    allowed: bool
    reasons: tuple[str, ...]


def evaluate_account_identity(expected: AccountProfile, observed: AccountObservation) -> IdentityDecision:
    reasons: list[str] = []
    if expected.expected_nickname.strip() != observed.nickname.strip():
        reasons.append("account nickname mismatch")
    if expected.expected_xhs_id.strip() != observed.xhs_id.strip():
        reasons.append("account xhs id mismatch")
    return IdentityDecision(allowed=not reasons, reasons=tuple(reasons))
