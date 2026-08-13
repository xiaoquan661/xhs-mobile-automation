from __future__ import annotations

from enum import StrEnum


class PageKind(StrEnum):
    HOME = "home"
    PROFILE = "profile"
    NOTE_DETAIL = "note_detail"
    COMMENT_COMPOSER = "comment_composer"
    MEDIA_PICKER = "media_picker"
    ALBUM_LIST = "album_list"
    SETTINGS = "settings"
    ACCOUNT_SWITCH = "account_switch"
    LOGIN = "login"
    FIRST_USE_CONSENT = "first_use_consent"
    RISK_CHALLENGE = "risk_challenge"
    UNKNOWN = "unknown"


class RiskKind(StrEnum):
    NONE = "none"
    LOGIN_REQUIRED = "login_required"
    FIRST_USE_CONSENT = "first_use_consent"
    VERIFICATION = "verification"
    RATE_LIMITED = "rate_limited"
    ACCOUNT_ABNORMAL = "account_abnormal"


class WorkflowStage(StrEnum):
    CREATED = "created"
    IDENTITY_CONFIRMED = "identity_confirmed"
    NOTE_CONFIRMED = "note_confirmed"
    COMPOSER_READY = "composer_ready"
    MEDIA_READY = "media_ready"
    PREPARED = "prepared"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    SUBMITTED = "submitted"
    BLOCKED = "blocked"


class OperationStatus(StrEnum):
    """Terminal result of a real interaction.

    UNCERTAIN is deliberately distinct from failure: callers must not retry it.
    """

    VERIFIED_SUCCESS = "verified_success"
    VERIFIED_FAILURE = "verified_failure"
    UNCERTAIN = "uncertain"
    BLOCKED = "blocked"
