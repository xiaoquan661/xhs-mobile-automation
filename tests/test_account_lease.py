from dataclasses import dataclass

from xhs_mobile.domain import AccountObservation, AccountProfile
from xhs_mobile.safety import AccountVerificationLease


@dataclass
class FakeSession:
    serial: str = "PHONE-001"
    identity: AccountObservation = AccountObservation("target", "200")


EXPECTED = AccountProfile("ACC02", "target", "200")


def test_lease_reuses_one_exact_identity_read_within_ttl() -> None:
    session = FakeSession()
    reads: list[str] = []
    now = [100.0]

    def read_identity(device: FakeSession) -> AccountObservation:
        reads.append(device.serial)
        return device.identity

    lease = AccountVerificationLease(read_identity, ttl_seconds=600, clock=lambda: now[0])
    assert lease.verify(session, EXPECTED).allowed is True
    now[0] = 699.0
    assert lease.verify(session, EXPECTED).allowed is True
    assert reads == ["PHONE-001"]


def test_lease_refreshes_after_expiry_or_explicit_invalidation() -> None:
    session = FakeSession()
    reads = 0
    now = [10.0]

    def read_identity(device: FakeSession) -> AccountObservation:
        nonlocal reads
        reads += 1
        return device.identity

    lease = AccountVerificationLease(read_identity, ttl_seconds=5, clock=lambda: now[0])
    lease.verify(session, EXPECTED)
    now[0] = 15.0
    lease.verify(session, EXPECTED)
    lease.invalidate("manual takeover")
    lease.verify(session, EXPECTED)
    assert reads == 3


def test_lease_is_bound_to_device_serial_and_mismatch_is_not_cached() -> None:
    session = FakeSession(identity=AccountObservation("wrong", "999"))
    reads = 0

    def read_identity(device: FakeSession) -> AccountObservation:
        nonlocal reads
        reads += 1
        return device.identity

    lease = AccountVerificationLease(read_identity)
    assert lease.verify(session, EXPECTED).allowed is False
    assert lease.context is None

    session.identity = AccountObservation("target", "200")
    assert lease.verify(session, EXPECTED).allowed is True
    session.serial = "PHONE-002"
    assert lease.verify(session, EXPECTED).allowed is True
    assert reads == 3
