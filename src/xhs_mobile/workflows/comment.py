from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from xhs_mobile.domain import WorkflowStage


class WorkflowEvent(StrEnum):
    CONFIRM_IDENTITY = "confirm_identity"
    CONFIRM_NOTE = "confirm_note"
    OPEN_COMPOSER = "open_composer"
    CONFIRM_MEDIA = "confirm_media"
    PREPARE = "prepare"
    REQUEST_CONFIRMATION = "request_confirmation"
    SUBMIT = "submit"
    BLOCK = "block"


class WorkflowTransitionError(RuntimeError):
    pass


TRANSITIONS = {
    (WorkflowStage.CREATED, WorkflowEvent.CONFIRM_IDENTITY): WorkflowStage.IDENTITY_CONFIRMED,
    (WorkflowStage.IDENTITY_CONFIRMED, WorkflowEvent.CONFIRM_NOTE): WorkflowStage.NOTE_CONFIRMED,
    (WorkflowStage.NOTE_CONFIRMED, WorkflowEvent.OPEN_COMPOSER): WorkflowStage.COMPOSER_READY,
    (WorkflowStage.COMPOSER_READY, WorkflowEvent.CONFIRM_MEDIA): WorkflowStage.MEDIA_READY,
    (WorkflowStage.COMPOSER_READY, WorkflowEvent.PREPARE): WorkflowStage.PREPARED,
    (WorkflowStage.MEDIA_READY, WorkflowEvent.PREPARE): WorkflowStage.PREPARED,
    (WorkflowStage.PREPARED, WorkflowEvent.REQUEST_CONFIRMATION): WorkflowStage.AWAITING_CONFIRMATION,
    (WorkflowStage.AWAITING_CONFIRMATION, WorkflowEvent.SUBMIT): WorkflowStage.SUBMITTED,
}


@dataclass(slots=True)
class CommentWorkflow:
    stage: WorkflowStage = WorkflowStage.CREATED

    def apply(self, event: WorkflowEvent) -> WorkflowStage:
        if event is WorkflowEvent.BLOCK:
            self.stage = WorkflowStage.BLOCKED
            return self.stage
        target = TRANSITIONS.get((self.stage, event))
        if target is None:
            raise WorkflowTransitionError(f"Invalid transition: {self.stage.value} + {event.value}")
        self.stage = target
        return self.stage

