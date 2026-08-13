from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import AccountObservation, AccountProfile

from .identity import IdentityDecision, evaluate_account_identity

IdentityReader = Callable[[DeviceSession], AccountObservation]
Clock = Callable[[], float]


@dataclass(frozen=True, slots=True)
class VerifiedAccountContext:
    """A short-lived account verification bound to one device serial."""

    serial: str
    account_ref: str
    observation: AccountObservation
    verified_at: float
    expires_at: float

    def is_valid_for(self, session: DeviceSession, expected: AccountProfile, now: float) -> bool:
        return (
            self.serial == session.serial
            and self.account_ref == expected.account_ref.strip().upper()
            and now < self.expires_at
        )


class AccountVerificationLease:
    """Reuse one exact identity read during a short, explicitly scoped batch.

    Every workflow still evaluates the expected account before its irreversible
    action. The expensive device navigation performed by ``read_identity`` is
    skipped while this lease remains valid.
    """

    def __init__(
        self,
        read_identity: IdentityReader,
        *,
        ttl_seconds: float = 1200.0,
        clock: Clock = monotonic,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._read_identity = read_identity
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._context: VerifiedAccountContext | None = None
        self._last_invalidation_reason: str | None = None

    @property
    def context(self) -> VerifiedAccountContext | None:
        return self._context

    @property
    def last_invalidation_reason(self) -> str | None:
        return self._last_invalidation_reason

    def verify(
        self,
        session: DeviceSession,
        expected: AccountProfile,
        *,
        force_refresh: bool = False,
    ) -> IdentityDecision:
        now = self._clock()
        context = self._context
        if not force_refresh and context is not None and context.is_valid_for(session, expected, now):
            return evaluate_account_identity(expected, context.observation)

        observation = self._read_identity(session)
        return self.attest(session, expected, observation, verified_at=now)

    def attest(
        self,
        session: DeviceSession,
        expected: AccountProfile,
        observation: AccountObservation,
        *,
        verified_at: float | None = None,
    ) -> IdentityDecision:
        decision = evaluate_account_identity(expected, observation)
        if not decision.allowed:
            self.invalidate("account identity mismatch")
            return decision

        now = self._clock() if verified_at is None else verified_at
        self._context = VerifiedAccountContext(
            serial=session.serial,
            account_ref=expected.account_ref.strip().upper(),
            observation=observation,
            verified_at=now,
            expires_at=now + self._ttl_seconds,
        )
        self._last_invalidation_reason = None
        return decision

    def invalidate(self, reason: str) -> None:
        normalized = reason.strip()
        if not normalized:
            raise ValueError("invalidation reason must not be blank")
        self._context = None
        self._last_invalidation_reason = normalized
