from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class LocatorKind(StrEnum):
    """Stable locator strategies understood by a future executor."""

    TEXT_EXACT = "text_exact"
    TEXT_CONTAINS = "text_contains"
    CLASS_NAME = "class_name"
    RESOURCE_ID = "resource_id"
    DESCRIPTION_EXACT = "description_exact"
    DESCRIPTION_CONTAINS = "description_contains"
    STRUCTURAL = "structural"


@dataclass(frozen=True)
class Locator:
    role: str
    strategy: LocatorKind
    value: str
    region: str | None = None


class ActionKind(StrEnum):
    """Reversible preparation actions only; publishing is intentionally absent."""

    VERIFY_IDENTITY = "verify_identity"
    OPEN_NOTE = "open_note"
    ASSERT_PAGE = "assert_page"
    TAP = "tap"
    ENTER_REDACTED_TEXT = "enter_redacted_text"
    SELECT_ALBUM = "select_album"
    SELECT_MEDIA_SLOT = "select_media_slot"
    VERIFY_MEDIA_SELECTION = "verify_media_selection"
    COMPLETE_MEDIA_SELECTION = "complete_media_selection"
    STOP_FOR_CONFIRMATION = "stop_for_confirmation"


@dataclass(frozen=True)
class PlannedAction:
    sequence: int
    kind: ActionKind
    purpose: str
    locator: Locator | None = None
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ActionPlan:
    plan_id: str
    workflow: str
    content_fingerprint: str
    actions: tuple[PlannedAction, ...]
    dry_run: bool = True
    executable: bool = False
    contains_irreversible_actions: bool = False
    publish_action_available: bool = False

    def to_safe_dict(self) -> dict[str, Any]:
        """Return a JSON-ready view that cannot contain the comment source text."""

        return asdict(self)
