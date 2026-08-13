import pytest

from xhs_mobile.domain import WorkflowStage
from xhs_mobile.workflows import CommentWorkflow, WorkflowEvent, WorkflowTransitionError


def test_comment_workflow_has_explicit_prepared_and_confirmation_states() -> None:
    workflow = CommentWorkflow()
    for event in (
        WorkflowEvent.CONFIRM_IDENTITY,
        WorkflowEvent.CONFIRM_NOTE,
        WorkflowEvent.OPEN_COMPOSER,
        WorkflowEvent.CONFIRM_MEDIA,
        WorkflowEvent.PREPARE,
        WorkflowEvent.REQUEST_CONFIRMATION,
    ):
        workflow.apply(event)
    assert workflow.stage is WorkflowStage.AWAITING_CONFIRMATION
    workflow.apply(WorkflowEvent.SUBMIT)
    assert workflow.stage is WorkflowStage.SUBMITTED


def test_submit_cannot_skip_confirmation() -> None:
    workflow = CommentWorkflow(stage=WorkflowStage.PREPARED)
    with pytest.raises(WorkflowTransitionError):
        workflow.apply(WorkflowEvent.SUBMIT)


def test_any_active_stage_can_be_blocked() -> None:
    workflow = CommentWorkflow(stage=WorkflowStage.COMPOSER_READY)
    assert workflow.apply(WorkflowEvent.BLOCK) is WorkflowStage.BLOCKED

