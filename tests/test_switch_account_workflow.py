from dataclasses import dataclass, field

from xhs_mobile.domain import (
    AccountObservation,
    AccountProfile,
    AccountRegistry,
    OperationStatus,
    PageKind,
    RiskKind,
)
from xhs_mobile.pages import PageObservation
from xhs_mobile.safety import AccountVerificationLease
from xhs_mobile.workflows import (
    AccountSelectionUncertain,
    SwitchAccountRequest,
    SwitchAccountServices,
    SwitchAccountWorkflow,
)


@dataclass
class FakeSession:
    serial: str = "PHONE-001"
    page: PageObservation = PageObservation(PageKind.PROFILE, RiskKind.NONE, ())
    identity: AccountObservation = AccountObservation("current", "100")
    operations: list[str] = field(default_factory=list)
    target_after_select: AccountObservation | None = None
    risk_after_select: bool = False


def registry() -> AccountRegistry:
    return AccountRegistry((AccountProfile("ACC02", "target", "200"),))


def services() -> SwitchAccountServices:
    def open_switcher(session: FakeSession) -> None:
        session.operations.append("open_switcher")
        session.page = PageObservation(PageKind.ACCOUNT_SWITCH, RiskKind.NONE, ())

    def select_account(session: FakeSession, profile: AccountProfile) -> None:
        session.operations.append(f"select:{profile.account_ref}")
        if session.risk_after_select:
            session.page = PageObservation(PageKind.RISK_CHALLENGE, RiskKind.VERIFICATION, ())
        else:
            session.page = PageObservation(PageKind.PROFILE, RiskKind.NONE, ())
            if session.target_after_select is not None:
                session.identity = session.target_after_select

    return SwitchAccountServices(
        observe_page=lambda session: session.page,
        read_identity=lambda session: session.identity,
        open_account_switcher=open_switcher,
        select_account=select_account,
    )


def test_switch_requires_exact_confirmation_before_device_navigation() -> None:
    session = FakeSession()
    result = SwitchAccountWorkflow(session, registry(), services()).execute(
        SwitchAccountRequest("ACC02", explicit_confirmation=False)
    )
    assert result.status is OperationStatus.BLOCKED
    assert session.operations == []


def test_switch_selects_once_and_verifies_both_identity_fields() -> None:
    session = FakeSession(target_after_select=AccountObservation("target", "200"))
    result = SwitchAccountWorkflow(session, registry(), services()).execute(
        SwitchAccountRequest("ACC02", explicit_confirmation=True)
    )
    assert result.status is OperationStatus.VERIFIED_SUCCESS
    assert session.operations == ["open_switcher", "select:ACC02"]


def test_risk_after_selection_is_uncertain_and_not_retryable() -> None:
    session = FakeSession(risk_after_select=True)
    result = SwitchAccountWorkflow(session, registry(), services()).execute(
        SwitchAccountRequest("ACC02", explicit_confirmation=True)
    )
    assert result.status is OperationStatus.UNCERTAIN
    assert result.action_attempted is True
    assert result.retry_allowed is False
    assert session.operations.count("select:ACC02") == 1


def test_successful_switch_seeds_batch_identity_lease() -> None:
    session = FakeSession(target_after_select=AccountObservation("target", "200"))
    lease = AccountVerificationLease(lambda device: device.identity)

    result = SwitchAccountWorkflow(
        session,
        registry(),
        services(),
        account_lease=lease,
    ).execute(SwitchAccountRequest("ACC02", explicit_confirmation=True))

    assert result.status is OperationStatus.VERIFIED_SUCCESS
    assert lease.context is not None
    assert lease.context.account_ref == "ACC02"
    assert lease.context.serial == "PHONE-001"


def test_adapter_uncertainty_after_single_selection_is_not_retryable() -> None:
    selected = 0

    def uncertain_selection(session: FakeSession, profile: AccountProfile) -> None:
        nonlocal selected
        selected += 1
        raise AccountSelectionUncertain("selected once but final page timed out")

    live_services = services()
    live_services = SwitchAccountServices(
        observe_page=live_services.observe_page,
        read_identity=live_services.read_identity,
        open_account_switcher=live_services.open_account_switcher,
        select_account=uncertain_selection,
    )
    result = SwitchAccountWorkflow(FakeSession(), registry(), live_services).execute(
        SwitchAccountRequest("ACC02", explicit_confirmation=True)
    )
    assert selected == 1
    assert result.status is OperationStatus.UNCERTAIN
    assert result.action_attempted is True
    assert result.retry_allowed is False
