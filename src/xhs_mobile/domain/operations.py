from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .models import OperationStatus


class OperationKind(StrEnum):
    SWITCH_ACCOUNT = "switch_account"
    LIKE = "like"
    POST_COMMENT = "post_comment"


@dataclass(frozen=True, slots=True)
class OperationResult:
    operation: OperationKind
    status: OperationStatus
    action_attempted: bool
    reasons: tuple[str, ...] = ()
    retry_allowed: bool = False

    def __post_init__(self) -> None:
        if self.status is OperationStatus.UNCERTAIN and self.retry_allowed:
            raise ValueError("uncertain operations must never be automatically retried")
