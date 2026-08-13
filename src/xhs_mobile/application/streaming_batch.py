from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from random import Random
from uuid import uuid4

from xhs_mobile.device import DeviceSession, ScreenshotFrame
from xhs_mobile.domain import (
    AccountRegistry,
    NextVideoStrategy,
    OperationResult,
    OperationStatus,
    StreamingBatchConfig,
    content_fingerprint,
    normalize_comment,
)
from xhs_mobile.safety import AccountVerificationLease
from xhs_mobile.workflows import (
    LikeRequest,
    LikeServices,
    LikeWorkflow,
    PostCommentRequest,
    PostCommentServices,
    PostCommentWorkflow,
)


@dataclass(frozen=True, slots=True)
class VideoCandidate:
    note_id: str
    author: str
    title: str

    def __post_init__(self) -> None:
        if not self.note_id.strip():
            raise ValueError("video note_id must not be blank")


@dataclass(frozen=True, slots=True)
class StreamingProposal:
    proposal_id: str
    batch_id: str
    sequence: int
    account_ref: str
    video: VideoCandidate
    comment_text: str
    comment_fingerprint: str
    screenshot_sha256: str
    screenshot: ScreenshotFrame = field(repr=False)


@dataclass(frozen=True, slots=True)
class StreamingConfirmation:
    proposal_id: str
    account_ref: str
    note_id: str
    comment_fingerprint: str
    approve_batch: bool


class StreamingBatchStatus(StrEnum):
    CREATED = "created"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    EXECUTING = "executing"
    COMPLETED = "completed"
    STOPPED = "stopped"


@dataclass(frozen=True, slots=True)
class StreamingBatchTransition:
    status: StreamingBatchStatus
    completed_count: int
    proposal: StreamingProposal | None = None
    like_result: OperationResult | None = None
    comment_result: OperationResult | None = None
    waited_seconds: float | None = None
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class StreamingBatchServices:
    open_discovery_feed: Callable[[DeviceSession], None]
    swipe_feed_once: Callable[[DeviceSession], None]
    list_visible_videos: Callable[[DeviceSession], tuple[VideoCandidate, ...]]
    open_video: Callable[[DeviceSession, VideoCandidate], None]
    read_current_video: Callable[[DeviceSession], VideoCandidate]
    capture_screen: Callable[[DeviceSession], ScreenshotFrame]
    generate_comment: Callable[[VideoCandidate, ScreenshotFrame], str]
    open_comment_composer: Callable[[DeviceSession], None]
    enter_comment: Callable[[DeviceSession, str], None]
    swipe_to_next_detail: Callable[[DeviceSession], None]
    wait: Callable[[float], None]


class StreamingBatchWorkflow:
    """Process one current video at a time and pause before every interaction pair."""

    def __init__(
        self,
        session: DeviceSession,
        registry: AccountRegistry,
        account_lease: AccountVerificationLease,
        like_services: LikeServices,
        comment_services: PostCommentServices,
        services: StreamingBatchServices,
        *,
        config: StreamingBatchConfig | None = None,
        random_source: Random | None = None,
        batch_id: str | None = None,
    ) -> None:
        self._session = session
        self._registry = registry
        self._account_lease = account_lease
        self._like_services = like_services
        self._comment_services = comment_services
        self._services = services
        self._config = config or StreamingBatchConfig()
        self._random = random_source or Random()
        self._batch_id = (batch_id or uuid4().hex).strip()
        if not self._batch_id:
            raise ValueError("batch_id must not be blank")
        self._status = StreamingBatchStatus.CREATED
        self._account_ref: str | None = None
        self._pending: StreamingProposal | None = None
        self._processed_note_ids: set[str] = set()
        self._batch_approved = False

    @property
    def status(self) -> StreamingBatchStatus:
        return self._status

    @property
    def completed_count(self) -> int:
        return len(self._processed_note_ids)

    def start(self, account_ref: str) -> StreamingBatchTransition:
        if self._status is not StreamingBatchStatus.CREATED:
            raise RuntimeError("streaming batch has already started")

        expected = self._registry.get(account_ref)
        identity = self._account_lease.verify(self._session, expected, force_refresh=True)
        if not identity.allowed:
            return self._stop(*identity.reasons)
        self._account_ref = expected.account_ref.strip().upper()

        selected = self._select_from_home()
        if selected is None:
            return self._stop("no visible unprocessed video candidate was found")
        return self._prepare_proposal(selected)

    def _select_from_home(self) -> VideoCandidate | None:
        self._services.open_discovery_feed(self._session)
        swipe_count = self._random.randint(
            self._config.initial_swipes_min,
            self._config.initial_swipes_max,
        )
        for _ in range(swipe_count):
            self._services.swipe_feed_once(self._session)

        candidates = tuple(
            candidate
            for candidate in self._unique_visible_candidates()
            if candidate.note_id.strip() not in self._processed_note_ids
        )
        if not candidates:
            return None
        selected = self._random.choice(candidates)
        self._services.open_video(self._session, selected)
        current = self._services.read_current_video(self._session)
        if current.note_id.strip() != selected.note_id.strip():
            return None
        return current

    def confirm(self, confirmation: StreamingConfirmation) -> StreamingBatchTransition:
        if self._status is not StreamingBatchStatus.AWAITING_CONFIRMATION or self._pending is None:
            raise RuntimeError("streaming batch is not awaiting confirmation")

        reasons = self._confirmation_reasons(confirmation, self._pending)
        if reasons:
            return StreamingBatchTransition(
                status=self._status,
                completed_count=self.completed_count,
                proposal=self._pending,
                reasons=tuple(reasons),
            )

        self._batch_approved = True
        return self._execute_approved_batch()

    def _execute_approved_batch(self) -> StreamingBatchTransition:
        while self.completed_count < self._config.target_count:
            if not self._batch_approved or self._pending is None:
                raise RuntimeError("approved streaming batch has no pending proposal")

            proposal = self._pending
            self._status = StreamingBatchStatus.EXECUTING
            like_result = LikeWorkflow(
                self._session,
                self._registry,
                self._like_services,
                account_lease=self._account_lease,
            ).execute(
                LikeRequest(
                    account_ref=proposal.account_ref,
                    note_id=proposal.video.note_id,
                )
            )
            if like_result.status is not OperationStatus.VERIFIED_SUCCESS:
                return self._stop_with_results(
                    "like did not reach a verified success state",
                    like_result=like_result,
                )

            self._services.open_comment_composer(self._session)
            self._services.enter_comment(self._session, proposal.comment_text)
            comment_result = PostCommentWorkflow(
                self._session,
                self._registry,
                self._comment_services,
                account_lease=self._account_lease,
            ).execute(
                PostCommentRequest(
                    account_ref=proposal.account_ref,
                    note_id=proposal.video.note_id,
                    comment_text=proposal.comment_text,
                    expected_fingerprint=proposal.comment_fingerprint,
                )
            )
            if comment_result.status is not OperationStatus.VERIFIED_SUCCESS:
                return self._stop_with_results(
                    "comment did not reach a verified success state",
                    like_result=like_result,
                    comment_result=comment_result,
                )

            self._processed_note_ids.add(proposal.video.note_id.strip())
            self._pending = None
            if self.completed_count >= self._config.target_count:
                self._status = StreamingBatchStatus.COMPLETED
                return StreamingBatchTransition(
                    status=self._status,
                    completed_count=self.completed_count,
                    like_result=like_result,
                    comment_result=comment_result,
                )

            waited_seconds = self._random.uniform(
                self._config.interval_seconds_min,
                self._config.interval_seconds_max,
            )
            self._services.wait(waited_seconds)
            current = self._select_next_video()
            if current is None:
                return self._stop_with_results(
                    "next video could not be selected",
                    like_result=like_result,
                    comment_result=comment_result,
                    waited_seconds=waited_seconds,
                )
            transition = self._prepare_proposal(
                current,
                like_result=like_result,
                comment_result=comment_result,
                waited_seconds=waited_seconds,
            )
            if transition.status is StreamingBatchStatus.STOPPED:
                return transition

        raise RuntimeError("streaming batch exited without a terminal result")

    def _select_next_video(self) -> VideoCandidate | None:
        if self._config.next_video_strategy is NextVideoStrategy.DETAIL_FEED:
            self._services.swipe_to_next_detail(self._session)
            return self._services.read_current_video(self._session)
        if self._config.next_video_strategy is NextVideoStrategy.HOME_RESTART:
            return self._select_from_home()
        raise RuntimeError(f"unsupported next video strategy: {self._config.next_video_strategy}")

    def _prepare_proposal(
        self,
        video: VideoCandidate,
        *,
        like_result: OperationResult | None = None,
        comment_result: OperationResult | None = None,
        waited_seconds: float | None = None,
    ) -> StreamingBatchTransition:
        note_id = video.note_id.strip()
        if note_id in self._processed_note_ids:
            return self._stop_with_results(
                "next video strategy did not reach a new video",
                like_result=like_result,
                comment_result=comment_result,
                waited_seconds=waited_seconds,
            )

        screenshot = self._services.capture_screen(self._session)
        comment_text = normalize_comment(self._services.generate_comment(video, screenshot))
        if not comment_text:
            return self._stop_with_results(
                "generated comment is blank",
                like_result=like_result,
                comment_result=comment_result,
                waited_seconds=waited_seconds,
            )

        fingerprint = content_fingerprint(comment_text)
        screenshot_sha256 = hashlib.sha256(screenshot.png).hexdigest()
        sequence = self.completed_count + 1
        proposal_seed = "\n".join(
            (
                self._batch_id,
                str(sequence),
                self._required_account_ref(),
                note_id,
                fingerprint,
                screenshot_sha256,
            )
        )
        proposal = StreamingProposal(
            proposal_id=hashlib.sha256(proposal_seed.encode("utf-8")).hexdigest()[:24],
            batch_id=self._batch_id,
            sequence=sequence,
            account_ref=self._required_account_ref(),
            video=video,
            comment_text=comment_text,
            comment_fingerprint=fingerprint,
            screenshot_sha256=screenshot_sha256,
            screenshot=screenshot,
        )
        self._pending = proposal
        self._status = StreamingBatchStatus.AWAITING_CONFIRMATION
        return StreamingBatchTransition(
            status=self._status,
            completed_count=self.completed_count,
            proposal=proposal,
            like_result=like_result,
            comment_result=comment_result,
            waited_seconds=waited_seconds,
        )

    def _unique_visible_candidates(self) -> tuple[VideoCandidate, ...]:
        unique: dict[str, VideoCandidate] = {}
        for candidate in self._services.list_visible_videos(self._session):
            unique.setdefault(candidate.note_id.strip(), candidate)
        return tuple(unique.values())

    @staticmethod
    def _confirmation_reasons(
        confirmation: StreamingConfirmation,
        proposal: StreamingProposal,
    ) -> list[str]:
        reasons: list[str] = []
        if confirmation.proposal_id != proposal.proposal_id:
            reasons.append("proposal confirmation mismatch")
        if confirmation.account_ref.strip().upper() != proposal.account_ref:
            reasons.append("confirmed account mismatch")
        if confirmation.note_id.strip() != proposal.video.note_id.strip():
            reasons.append("confirmed note mismatch")
        if confirmation.comment_fingerprint != proposal.comment_fingerprint:
            reasons.append("confirmed comment fingerprint mismatch")
        if not confirmation.approve_batch:
            reasons.append("explicit streaming batch approval is missing")
        return reasons

    def _required_account_ref(self) -> str:
        if self._account_ref is None:
            raise RuntimeError("batch account has not been verified")
        return self._account_ref

    def _stop(self, *reasons: str) -> StreamingBatchTransition:
        self._status = StreamingBatchStatus.STOPPED
        self._pending = None
        return StreamingBatchTransition(
            status=self._status,
            completed_count=self.completed_count,
            reasons=tuple(reasons),
        )

    def _stop_with_results(
        self,
        reason: str,
        *,
        like_result: OperationResult | None = None,
        comment_result: OperationResult | None = None,
        waited_seconds: float | None = None,
    ) -> StreamingBatchTransition:
        transition = self._stop(reason)
        return StreamingBatchTransition(
            status=transition.status,
            completed_count=transition.completed_count,
            like_result=like_result,
            comment_result=comment_result,
            waited_seconds=waited_seconds,
            reasons=transition.reasons,
        )
