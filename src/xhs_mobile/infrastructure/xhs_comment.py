from __future__ import annotations

from collections.abc import Callable
from time import monotonic, sleep

from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import AccountObservation, CommentSubmissionObservation, PageKind, normalize_comment
from xhs_mobile.pages import PageObservation
from xhs_mobile.workflows import PostCommentServices

from .live_ui import (
    LiveUiError,
    capture_snapshot,
    clickable_targets_for_label,
    node_center,
)

IdentityReader = Callable[[DeviceSession], AccountObservation]
NoteIdReader = Callable[[DeviceSession], str]
CommentCountReader = Callable[[DeviceSession], int | None]

_FAILURE_SIGNALS = (
    "发送失败",
    "评论失败",
    "内容不符合社区规范",
    "评论内容违规",
)


class XhsCommentAdapter:
    """Production live services for the final, single-click comment submission step.

    Note identity and comment count remain injected because the current XHS UI does
    not expose either through one stable, version-independent selector. Callers must
    supply readers calibrated for their navigation context; returning ``None`` from
    the count reader is safe and leaves the result dependent on comment visibility.
    """

    def __init__(
        self,
        *,
        read_identity: IdentityReader,
        read_note_id: NoteIdReader,
        read_comment_count: CommentCountReader,
        observation_timeout: float = 8.0,
        poll_interval: float = 0.5,
    ) -> None:
        if observation_timeout <= 0:
            raise ValueError("observation_timeout must be positive")
        if poll_interval <= 0:
            raise ValueError("poll_interval must be positive")
        self._read_identity = read_identity
        self._read_note_id = read_note_id
        self._read_comment_count = read_comment_count
        self._observation_timeout = observation_timeout
        self._poll_interval = poll_interval
        self._submitted_text: str | None = None

    def services(self) -> PostCommentServices:
        return PostCommentServices(
            observe_page=self.observe_page,
            read_identity=self._read_identity,
            read_note_id=self._read_note_id,
            read_editor_text=self.read_editor_text,
            count_send_controls=self.count_send_controls,
            read_comment_count=self._read_comment_count,
            tap_send_once=self.tap_send_once,
            observe_submission=self.observe_submission,
        )

    @staticmethod
    def observe_page(session: DeviceSession) -> PageObservation:
        return capture_snapshot(session).page

    @staticmethod
    def read_editor_text(session: DeviceSession) -> str:
        snapshot = capture_snapshot(session)
        if snapshot.page.blocked:
            raise LiveUiError(f"blocked risk state: {snapshot.page.risk.value}")
        if snapshot.page.page is not PageKind.COMMENT_COMPOSER:
            raise LiveUiError(f"comment composer is not active: {snapshot.page.page.value}")
        editors = tuple(
            node
            for node in snapshot.document.nodes
            if node.class_name == "android.widget.EditText" and node.enabled
        )
        if len(editors) != 1:
            raise LiveUiError(f"expected exactly one comment editor, observed {len(editors)}")
        return editors[0].text

    @staticmethod
    def count_send_controls(session: DeviceSession) -> int:
        snapshot = capture_snapshot(session)
        if snapshot.page.blocked or snapshot.page.page is not PageKind.COMMENT_COMPOSER:
            return 0
        return len(clickable_targets_for_label(snapshot.document, "发送"))

    def tap_send_once(self, session: DeviceSession) -> None:
        # Take one fresh hierarchy and derive both editor text and the unique send
        # target from that same frame. No selector lookup or retry occurs after tap.
        snapshot = capture_snapshot(session)
        if snapshot.page.blocked:
            raise LiveUiError(f"blocked risk state: {snapshot.page.risk.value}")
        if snapshot.page.page is not PageKind.COMMENT_COMPOSER:
            raise LiveUiError(f"comment composer is not active: {snapshot.page.page.value}")

        editors = tuple(
            node
            for node in snapshot.document.nodes
            if node.class_name == "android.widget.EditText" and node.enabled
        )
        send_targets = clickable_targets_for_label(snapshot.document, "发送")
        if len(editors) != 1:
            raise LiveUiError(f"expected exactly one comment editor, observed {len(editors)}")
        if len(send_targets) != 1:
            raise LiveUiError(f"expected exactly one send control, observed {len(send_targets)}")
        submitted = normalize_comment(editors[0].text)
        if not submitted:
            raise LiveUiError("comment editor is blank")

        self._submitted_text = submitted
        session.tap(*node_center(send_targets[0]))

    def observe_submission(self, session: DeviceSession) -> CommentSubmissionObservation:
        deadline = monotonic() + self._observation_timeout
        last = CommentSubmissionObservation(
            editor_open=True,
            comment_count=None,
            comment_visible=False,
        )
        while True:
            snapshot = capture_snapshot(session)
            editor_open = snapshot.page.page is PageKind.COMMENT_COMPOSER
            failure = self._failure_signal(snapshot.document.labels())
            comment_visible = bool(
                self._submitted_text
                and any(normalize_comment(label) == self._submitted_text for label in snapshot.document.labels())
            )
            comment_count = self._read_comment_count(session)
            last = CommentSubmissionObservation(
                editor_open=editor_open,
                comment_count=comment_count,
                comment_visible=comment_visible,
                failure_signal=failure,
            )
            if failure or comment_visible:
                return last
            # A closed editor plus a readable count is enough for the workflow to
            # compare against its pre-click baseline. Otherwise keep polling.
            if not editor_open and comment_count is not None:
                return last
            if monotonic() >= deadline:
                return last
            sleep(self._poll_interval)

    @staticmethod
    def _failure_signal(labels: tuple[str, ...]) -> str | None:
        for signal in _FAILURE_SIGNALS:
            if any(signal in label for label in labels):
                return signal
        return None
