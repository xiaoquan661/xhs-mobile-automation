from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from xhs_mobile.actions.models import ActionKind, ActionPlan, Locator, LocatorKind, PlannedAction
from xhs_mobile.actions.resolver import LocatorResolver
from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import PageKind, RiskKind, content_fingerprint
from xhs_mobile.pages import detect_page
from xhs_mobile.perception import UiDocument

AccountReader = Callable[[DeviceSession], str]
NoteNavigator = Callable[[DeviceSession, str], None]
NoteReader = Callable[[DeviceSession], str]


class ExecutionStatus(StrEnum):
    STOPPED_FOR_CONFIRMATION = "stopped_for_confirmation"
    COMPLETED = "completed"


@dataclass(frozen=True)
class ExecutionServices:
    read_account_ref: AccountReader
    open_note: NoteNavigator
    read_note_id: NoteReader


@dataclass(frozen=True)
class ExecutionRequest:
    plan: ActionPlan
    comment_text: str
    explicit_live_confirmation: bool


@dataclass(frozen=True)
class ExecutedStep:
    sequence: int
    kind: ActionKind
    outcome: str


@dataclass(frozen=True)
class ExecutionReport:
    plan_id: str
    status: ExecutionStatus
    content_fingerprint: str
    steps: tuple[ExecutedStep, ...]
    published: bool = False


class PreparationExecutor:
    """Execute reversible comment preparation and always stop before publishing."""

    def __init__(
        self,
        session: DeviceSession,
        resolver: LocatorResolver,
        services: ExecutionServices,
        *,
        element_timeout: float = 10.0,
    ) -> None:
        if element_timeout <= 0:
            raise ValueError("element_timeout must be positive")
        self._session = session
        self._resolver = resolver
        self._services = services
        self._element_timeout = element_timeout

    def execute(self, request: ExecutionRequest) -> ExecutionReport:
        self._preflight(request)
        completed: list[ExecutedStep] = []
        for action in request.plan.actions:
            if action.kind is ActionKind.STOP_FOR_CONFIRMATION:
                completed.append(ExecutedStep(action.sequence, action.kind, "stopped"))
                return ExecutionReport(
                    plan_id=request.plan.plan_id,
                    status=ExecutionStatus.STOPPED_FOR_CONFIRMATION,
                    content_fingerprint=request.plan.content_fingerprint,
                    steps=tuple(completed),
                )
            self._execute_action(action, request.comment_text)
            completed.append(ExecutedStep(action.sequence, action.kind, "completed"))
        return ExecutionReport(
            plan_id=request.plan.plan_id,
            status=ExecutionStatus.COMPLETED,
            content_fingerprint=request.plan.content_fingerprint,
            steps=tuple(completed),
        )

    def _preflight(self, request: ExecutionRequest) -> None:
        if not request.explicit_live_confirmation:
            raise PermissionError("explicit live execution confirmation is required")
        if request.plan.contains_irreversible_actions or request.plan.publish_action_available:
            raise PermissionError("plans containing irreversible or publishing actions are not supported")
        if content_fingerprint(request.comment_text) != request.plan.content_fingerprint:
            raise ValueError("comment text does not match the plan fingerprint")
        for action in request.plan.actions:
            locator = self._execution_locator(action)
            if locator is not None:
                self._resolver.resolve(locator)

    def _execute_action(self, action: PlannedAction, comment_text: str) -> None:
        if action.kind is ActionKind.VERIFY_IDENTITY:
            expected = str(action.details.get("expected_account_ref") or "")
            if self._services.read_account_ref(self._session) != expected:
                raise RuntimeError("account identity mismatch")
            return
        if action.kind is ActionKind.OPEN_NOTE:
            note_id = str(action.details.get("expected_note_id") or "")
            self._services.open_note(self._session, note_id)
            return
        if action.kind is ActionKind.ASSERT_PAGE:
            self._assert_page(action)
            return
        if action.kind in {ActionKind.TAP, ActionKind.SELECT_ALBUM, ActionKind.COMPLETE_MEDIA_SELECTION}:
            query = self._resolver.resolve(self._required_locator(action))
            self._session.tap_element(query, timeout=self._element_timeout)
            return
        if action.kind is ActionKind.ENTER_REDACTED_TEXT:
            query = self._resolver.resolve(self._required_locator(action))
            self._session.set_element_text(query, comment_text, clear=True, timeout=self._element_timeout)
            return
        if action.kind is ActionKind.SELECT_MEDIA_SLOT:
            query = self._resolver.resolve(self._required_media_slot_locator(action))
            self._session.tap_element(query, timeout=self._element_timeout)
            return
        if action.kind is ActionKind.VERIFY_MEDIA_SELECTION:
            expected = int(action.details.get("expected_selected_count") or 0)
            document = UiDocument.parse(self._session.hierarchy())
            observed = sum(1 for node in document.nodes if node.selected)
            if observed != expected:
                raise RuntimeError(f"media selection mismatch: expected {expected}, observed {observed}")
            return
        raise RuntimeError(f"unsupported preparation action: {action.kind.value}")

    def _assert_page(self, action: PlannedAction) -> None:
        expected = PageKind(str(action.details.get("expected_page") or PageKind.UNKNOWN.value))
        observation = detect_page(self._session.info().current_activity, UiDocument.parse(self._session.hierarchy()))
        if observation.risk is not RiskKind.NONE:
            raise RuntimeError(f"blocked risk state: {observation.risk.value}")
        if observation.page is not expected:
            raise RuntimeError(f"page mismatch: expected {expected.value}, observed {observation.page.value}")
        expected_note_id = str(action.details.get("expected_note_id") or "")
        if expected_note_id and self._services.read_note_id(self._session) != expected_note_id:
            raise RuntimeError("note identity mismatch")

    def _execution_locator(self, action: PlannedAction) -> Locator | None:
        if action.kind is ActionKind.SELECT_MEDIA_SLOT:
            return self._required_media_slot_locator(action)
        if action.kind in {
            ActionKind.TAP,
            ActionKind.ENTER_REDACTED_TEXT,
            ActionKind.SELECT_ALBUM,
            ActionKind.COMPLETE_MEDIA_SELECTION,
        }:
            return self._required_locator(action)
        return None

    @staticmethod
    def _required_locator(action: PlannedAction) -> Locator:
        if action.locator is None:
            raise RuntimeError(f"action requires a locator: {action.kind.value}")
        return action.locator

    @staticmethod
    def _required_media_slot_locator(action: PlannedAction) -> Locator:
        slot = int(action.details.get("image_slot") or 0)
        if slot < 1:
            raise RuntimeError("media slot action requires a positive image_slot")
        return Locator(
            role=f"media_slot_{slot}",
            strategy=LocatorKind.STRUCTURAL,
            value=f"media_picker.slot.{slot}",
        )
