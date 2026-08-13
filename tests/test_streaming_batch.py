from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from xhs_mobile.application import (
    NextVideoStrategy,
    StreamingBatchConfig,
    StreamingBatchServices,
    StreamingBatchStatus,
    StreamingBatchWorkflow,
    StreamingConfirmation,
    VideoCandidate,
)
from xhs_mobile.device import ScreenshotFrame
from xhs_mobile.domain import (
    AccountObservation,
    AccountProfile,
    AccountRegistry,
    CommentSubmissionObservation,
    LikeObservation,
    OperationStatus,
    PageKind,
    RiskKind,
)
from xhs_mobile.infrastructure import load_streaming_batch_config
from xhs_mobile.pages import PageObservation
from xhs_mobile.safety import AccountVerificationLease
from xhs_mobile.workflows import LikeServices, PostCommentServices

VIDEOS = (
    VideoCandidate("note-1", "author-1", "title-1"),
    VideoCandidate("note-2", "author-2", "title-2"),
    VideoCandidate("note-3", "author-3", "title-3"),
    VideoCandidate("note-4", "author-4", "title-4"),
)


@dataclass
class FakeSession:
    serial: str = "PHONE-001"
    page: PageObservation = PageObservation(PageKind.HOME, RiskKind.NONE, ())
    identity: AccountObservation = AccountObservation("target", "200")
    current: VideoCandidate | None = None
    next_videos: list[VideoCandidate] = field(default_factory=lambda: [VIDEOS[2], VIDEOS[3]])
    editor_text: str = ""
    liked: dict[str, bool] = field(default_factory=dict)
    like_counts: dict[str, int] = field(default_factory=dict)
    comment_counts: dict[str, int] = field(default_factory=dict)
    operations: list[tuple[str, object]] = field(default_factory=list)
    identity_reads: int = 0
    inconclusive_like: bool = False
    home_visits: int = 0

    def note_id(self) -> str:
        assert self.current is not None
        return self.current.note_id


def registry() -> AccountRegistry:
    return AccountRegistry((AccountProfile("ACC02", "target", "200"),))


def identity_reader(session: FakeSession) -> AccountObservation:
    session.identity_reads += 1
    session.operations.append(("read_identity", session.serial))
    return session.identity


def like_services() -> LikeServices:
    def read_like(session: FakeSession) -> LikeObservation:
        note_id = session.note_id()
        if session.inconclusive_like and session.liked.get(note_id, False):
            return LikeObservation(None, None)
        return LikeObservation(
            session.liked.get(note_id, False),
            session.like_counts.get(note_id, 20),
        )

    def tap_like(session: FakeSession) -> None:
        note_id = session.note_id()
        session.operations.append(("tap_like", note_id))
        session.liked[note_id] = True
        if not session.inconclusive_like:
            session.like_counts[note_id] = session.like_counts.get(note_id, 20) + 1

    return LikeServices(
        observe_page=lambda session: session.page,
        read_identity=identity_reader,
        read_note_id=lambda session: session.note_id(),
        read_like=read_like,
        tap_like_once=tap_like,
    )


def comment_services() -> PostCommentServices:
    def tap_send(session: FakeSession) -> None:
        note_id = session.note_id()
        session.operations.append(("tap_send", note_id))
        session.comment_counts[note_id] = session.comment_counts.get(note_id, 10) + 1
        session.page = PageObservation(PageKind.NOTE_DETAIL, RiskKind.NONE, ())

    def submission(session: FakeSession) -> CommentSubmissionObservation:
        return CommentSubmissionObservation(
            editor_open=False,
            comment_count=session.comment_counts.get(session.note_id(), 10),
            comment_visible=False,
        )

    return PostCommentServices(
        observe_page=lambda session: session.page,
        read_identity=identity_reader,
        read_note_id=lambda session: session.note_id(),
        read_editor_text=lambda session: session.editor_text,
        count_send_controls=lambda session: 1,
        read_comment_count=lambda session: session.comment_counts.get(session.note_id(), 10),
        tap_send_once=tap_send,
        observe_submission=submission,
    )


def streaming_services(*, duplicate_next: bool = False) -> StreamingBatchServices:
    def open_feed(session: FakeSession) -> None:
        session.operations.append(("open_feed", "home"))
        session.home_visits += 1
        session.page = PageObservation(PageKind.HOME, RiskKind.NONE, ())

    def visible_videos(session: FakeSession) -> tuple[VideoCandidate, ...]:
        offset = min(max(session.home_visits - 1, 0), len(VIDEOS) - 2)
        return (VIDEOS[offset], VIDEOS[offset + 1], VIDEOS[offset + 1])

    def swipe_feed(session: FakeSession) -> None:
        session.operations.append(("swipe_feed", "next"))

    def open_video(session: FakeSession, video: VideoCandidate) -> None:
        session.operations.append(("open_video", video.note_id))
        session.current = video
        session.page = PageObservation(PageKind.NOTE_DETAIL, RiskKind.NONE, ())

    def capture(session: FakeSession) -> ScreenshotFrame:
        session.operations.append(("capture", session.note_id()))
        payload = b"\x89PNG\r\n\x1a\n" + session.note_id().encode("ascii")
        return ScreenshotFrame(payload, 720, 1600)

    def generate(video: VideoCandidate, frame: ScreenshotFrame) -> str:
        assert frame.png.startswith(b"\x89PNG")
        return f"comment for {video.note_id}"

    def open_composer(session: FakeSession) -> None:
        session.operations.append(("open_composer", session.note_id()))
        session.page = PageObservation(PageKind.COMMENT_COMPOSER, RiskKind.NONE, ())

    def enter_comment(session: FakeSession, text: str) -> None:
        session.operations.append(("enter_comment", session.note_id()))
        session.editor_text = text

    def swipe_detail(session: FakeSession) -> None:
        session.operations.append(("swipe_detail", session.note_id()))
        if not duplicate_next:
            session.current = session.next_videos.pop(0)
        session.page = PageObservation(PageKind.NOTE_DETAIL, RiskKind.NONE, ())

    return StreamingBatchServices(
        open_discovery_feed=open_feed,
        swipe_feed_once=swipe_feed,
        list_visible_videos=visible_videos,
        open_video=open_video,
        read_current_video=lambda session: session.current,
        capture_screen=capture,
        generate_comment=generate,
        open_comment_composer=open_composer,
        enter_comment=enter_comment,
        swipe_to_next_detail=swipe_detail,
        wait=lambda seconds: session_wait_not_available(seconds),
    )


def session_wait_not_available(seconds: float) -> None:
    raise AssertionError(f"unbound wait service called with {seconds}")


def bound_streaming_services(session: FakeSession, *, duplicate_next: bool = False) -> StreamingBatchServices:
    services = streaming_services(duplicate_next=duplicate_next)
    return StreamingBatchServices(
        open_discovery_feed=services.open_discovery_feed,
        swipe_feed_once=services.swipe_feed_once,
        list_visible_videos=services.list_visible_videos,
        open_video=services.open_video,
        read_current_video=services.read_current_video,
        capture_screen=services.capture_screen,
        generate_comment=services.generate_comment,
        open_comment_composer=services.open_comment_composer,
        enter_comment=services.enter_comment,
        swipe_to_next_detail=services.swipe_to_next_detail,
        wait=lambda seconds: session.operations.append(("wait", seconds)),
    )


def workflow(
    session: FakeSession,
    *,
    duplicate_next: bool = False,
    next_video_strategy: NextVideoStrategy = NextVideoStrategy.DETAIL_FEED,
) -> StreamingBatchWorkflow:
    lease = AccountVerificationLease(identity_reader)
    return StreamingBatchWorkflow(
        session,
        registry(),
        lease,
        like_services(),
        comment_services(),
        bound_streaming_services(session, duplicate_next=duplicate_next),
        config=StreamingBatchConfig(
            target_count=3,
            initial_swipes_min=1,
            initial_swipes_max=3,
            interval_seconds_min=2,
            interval_seconds_max=5,
            next_video_strategy=next_video_strategy,
        ),
        batch_id="batch-test",
    )


def confirmation_for(proposal) -> StreamingConfirmation:
    return StreamingConfirmation(
        proposal_id=proposal.proposal_id,
        account_ref=proposal.account_ref,
        note_id=proposal.video.note_id,
        comment_fingerprint=proposal.comment_fingerprint,
        approve_batch=True,
    )


def test_streaming_batch_processes_three_videos_without_relocation() -> None:
    session = FakeSession()
    batch = workflow(session)

    transition = batch.start("ACC02")
    assert transition.status is StreamingBatchStatus.AWAITING_CONFIRMATION
    assert transition.proposal is not None
    assert transition.proposal.sequence == 1
    transition = batch.confirm(confirmation_for(transition.proposal))

    assert transition.status is StreamingBatchStatus.COMPLETED
    assert transition.completed_count == 3
    assert session.identity_reads == 1
    assert len([item for item in session.operations if item[0] == "tap_like"]) == 3
    assert len([item for item in session.operations if item[0] == "tap_send"]) == 3
    assert len([item for item in session.operations if item[0] == "swipe_detail"]) == 2
    assert len([item for item in session.operations if item[0] == "capture"]) == 3
    waits = [float(item[1]) for item in session.operations if item[0] == "wait"]
    assert len(waits) == 2
    assert all(2 <= seconds <= 5 for seconds in waits)
    assert 1 <= len([item for item in session.operations if item[0] == "swipe_feed"]) <= 3


def test_missing_initial_batch_approval_does_not_touch_irreversible_controls() -> None:
    session = FakeSession()
    batch = workflow(session)
    transition = batch.start("ACC02")
    assert transition.proposal is not None
    proposal = transition.proposal

    result = batch.confirm(
        StreamingConfirmation(
            proposal_id=proposal.proposal_id,
            account_ref=proposal.account_ref,
            note_id=proposal.video.note_id,
            comment_fingerprint=proposal.comment_fingerprint,
            approve_batch=False,
        )
    )

    assert result.status is StreamingBatchStatus.AWAITING_CONFIRMATION
    assert result.proposal == proposal
    assert result.reasons == ("explicit streaming batch approval is missing",)
    assert not any(item[0] in {"tap_like", "tap_send"} for item in session.operations)


def test_inconclusive_like_stops_batch_without_comment_or_retry() -> None:
    session = FakeSession(inconclusive_like=True)
    batch = workflow(session)
    transition = batch.start("ACC02")
    assert transition.proposal is not None

    result = batch.confirm(confirmation_for(transition.proposal))

    assert result.status is StreamingBatchStatus.STOPPED
    assert result.like_result is not None
    assert result.like_result.status is OperationStatus.UNCERTAIN
    assert len([item for item in session.operations if item[0] == "tap_like"]) == 1
    assert not any(item[0] in {"tap_send", "wait", "swipe_detail"} for item in session.operations)


def test_duplicate_after_detail_swipe_stops_instead_of_relocating() -> None:
    session = FakeSession()
    batch = workflow(session, duplicate_next=True)
    transition = batch.start("ACC02")
    assert transition.proposal is not None

    result = batch.confirm(confirmation_for(transition.proposal))

    assert result.status is StreamingBatchStatus.STOPPED
    assert result.completed_count == 1
    assert result.reasons == ("next video strategy did not reach a new video",)
    assert len([item for item in session.operations if item[0] == "swipe_detail"]) == 1
    assert len([item for item in session.operations if item[0] == "open_video"]) == 1


def test_home_restart_strategy_returns_home_and_selects_each_video_again() -> None:
    session = FakeSession()
    batch = workflow(session, next_video_strategy=NextVideoStrategy.HOME_RESTART)
    transition = batch.start("ACC02")
    assert transition.proposal is not None

    result = batch.confirm(confirmation_for(transition.proposal))

    assert result.status is StreamingBatchStatus.COMPLETED
    assert result.completed_count == 3
    assert session.identity_reads == 1
    assert len([item for item in session.operations if item[0] == "open_feed"]) == 3
    assert len([item for item in session.operations if item[0] == "open_video"]) == 3
    assert not any(item[0] == "swipe_detail" for item in session.operations)
    opened = [str(item[1]) for item in session.operations if item[0] == "open_video"]
    assert len(set(opened)) == 3


def test_project_streaming_config_loads_three_video_batch() -> None:
    config = load_streaming_batch_config(Path("config/interaction.toml"))
    assert config.target_count == 3
    assert config.next_video_strategy is NextVideoStrategy.HOME_RESTART
    assert config.initial_swipes_min <= config.initial_swipes_max
    assert config.interval_seconds_min <= config.interval_seconds_max
