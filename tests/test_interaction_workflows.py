from dataclasses import dataclass, field

from xhs_mobile.domain import (
    AccountObservation,
    AccountProfile,
    AccountRegistry,
    CommentSubmissionObservation,
    LikeObservation,
    OperationStatus,
    PageKind,
    RiskKind,
    content_fingerprint,
)
from xhs_mobile.pages import PageObservation
from xhs_mobile.safety import AccountVerificationLease
from xhs_mobile.workflows import (
    LikeRequest,
    LikeServices,
    LikeWorkflow,
    PostCommentRequest,
    PostCommentServices,
    PostCommentWorkflow,
)


@dataclass
class FakeSession:
    serial: str = "PHONE-001"
    page: PageObservation = PageObservation(PageKind.NOTE_DETAIL, RiskKind.NONE, ())
    identity: AccountObservation = AccountObservation("target", "200")
    note_id: str = "note-1"
    like_reads: list[LikeObservation] = field(default_factory=list)
    editor_text: str = "confirmed comment"
    send_count: int = 1
    baseline_comments: int | None = 10
    submission: CommentSubmissionObservation = CommentSubmissionObservation(False, 11, False)
    operations: list[str] = field(default_factory=list)


def registry() -> AccountRegistry:
    return AccountRegistry((AccountProfile("ACC02", "target", "200"),))


def test_like_clicks_once_and_accepts_counter_increment() -> None:
    session = FakeSession(like_reads=[LikeObservation(False, 20), LikeObservation(False, 21)])
    services = LikeServices(
        observe_page=lambda device: device.page,
        read_identity=lambda device: device.identity,
        read_note_id=lambda device: device.note_id,
        read_like=lambda device: device.like_reads.pop(0),
        tap_like_once=lambda device: device.operations.append("tap_like"),
    )
    result = LikeWorkflow(session, registry(), services).execute(LikeRequest("ACC02", "note-1"))
    assert result.status is OperationStatus.VERIFIED_SUCCESS
    assert session.operations == ["tap_like"]


def test_like_inconclusive_result_is_never_retried() -> None:
    session = FakeSession(like_reads=[LikeObservation(False, 20), LikeObservation(None, None)])
    services = LikeServices(
        observe_page=lambda device: device.page,
        read_identity=lambda device: device.identity,
        read_note_id=lambda device: device.note_id,
        read_like=lambda device: device.like_reads.pop(0),
        tap_like_once=lambda device: device.operations.append("tap_like"),
    )
    result = LikeWorkflow(session, registry(), services).execute(LikeRequest("ACC02", "note-1"))
    assert result.status is OperationStatus.UNCERTAIN
    assert result.retry_allowed is False
    assert session.operations == ["tap_like"]


def comment_services() -> PostCommentServices:
    return PostCommentServices(
        observe_page=lambda device: device.page,
        read_identity=lambda device: device.identity,
        read_note_id=lambda device: device.note_id,
        read_editor_text=lambda device: device.editor_text,
        count_send_controls=lambda device: device.send_count,
        read_comment_count=lambda device: device.baseline_comments,
        tap_send_once=lambda device: device.operations.append("tap_send"),
        observe_submission=lambda device: device.submission,
    )


def test_comment_requires_matching_text_and_fingerprint_before_any_click() -> None:
    session = FakeSession(editor_text="different")
    text = "confirmed comment"
    request = PostCommentRequest("ACC02", "note-1", text, content_fingerprint(text))
    result = PostCommentWorkflow(session, registry(), comment_services()).execute(request)
    assert result.status is OperationStatus.BLOCKED
    assert session.operations == []


def test_comment_send_is_clicked_once_and_counter_increment_verifies_success() -> None:
    session = FakeSession(page=PageObservation(PageKind.COMMENT_COMPOSER, RiskKind.NONE, ()))
    text = "confirmed comment"
    request = PostCommentRequest("ACC02", "note-1", text, content_fingerprint(text))
    result = PostCommentWorkflow(session, registry(), comment_services()).execute(request)
    assert result.status is OperationStatus.VERIFIED_SUCCESS
    assert session.operations == ["tap_send"]


def test_comment_without_deterministic_postcondition_is_uncertain() -> None:
    session = FakeSession(
        page=PageObservation(PageKind.COMMENT_COMPOSER, RiskKind.NONE, ()),
        submission=CommentSubmissionObservation(False, 10, False),
    )
    text = "confirmed comment"
    request = PostCommentRequest("ACC02", "note-1", text, content_fingerprint(text))
    result = PostCommentWorkflow(session, registry(), comment_services()).execute(request)
    assert result.status is OperationStatus.UNCERTAIN
    assert result.retry_allowed is False
    assert session.operations == ["tap_send"]


def test_like_and_comment_share_one_batch_identity_verification() -> None:
    session = FakeSession(like_reads=[LikeObservation(False, 20), LikeObservation(True, 21)])
    identity_reads = 0

    def read_identity(device: FakeSession) -> AccountObservation:
        nonlocal identity_reads
        identity_reads += 1
        return device.identity

    lease = AccountVerificationLease(read_identity)
    like_services = LikeServices(
        observe_page=lambda device: device.page,
        read_identity=read_identity,
        read_note_id=lambda device: device.note_id,
        read_like=lambda device: device.like_reads.pop(0),
        tap_like_once=lambda device: device.operations.append("tap_like"),
    )
    like_result = LikeWorkflow(
        session,
        registry(),
        like_services,
        account_lease=lease,
    ).execute(LikeRequest("ACC02", "note-1"))

    session.page = PageObservation(PageKind.COMMENT_COMPOSER, RiskKind.NONE, ())
    text = "confirmed comment"
    comment_result = PostCommentWorkflow(
        session,
        registry(),
        comment_services(),
        account_lease=lease,
    ).execute(PostCommentRequest("ACC02", "note-1", text, content_fingerprint(text)))

    assert like_result.status is OperationStatus.VERIFIED_SUCCESS
    assert comment_result.status is OperationStatus.VERIFIED_SUCCESS
    assert identity_reads == 1


def test_risk_page_invalidates_shared_identity_verification() -> None:
    session = FakeSession(like_reads=[LikeObservation(False, 20)])
    reads = 0

    def read_identity(device: FakeSession) -> AccountObservation:
        nonlocal reads
        reads += 1
        return device.identity

    lease = AccountVerificationLease(read_identity)
    assert lease.verify(session, registry().get("ACC02")).allowed is True
    session.page = PageObservation(PageKind.RISK_CHALLENGE, RiskKind.VERIFICATION, ())
    services = LikeServices(
        observe_page=lambda device: device.page,
        read_identity=read_identity,
        read_note_id=lambda device: device.note_id,
        read_like=lambda device: device.like_reads.pop(0),
        tap_like_once=lambda device: device.operations.append("tap_like"),
    )

    result = LikeWorkflow(session, registry(), services, account_lease=lease).execute(
        LikeRequest("ACC02", "note-1")
    )

    assert result.status is OperationStatus.BLOCKED
    assert lease.context is None
    assert lease.last_invalidation_reason == "blocked risk state: verification"
