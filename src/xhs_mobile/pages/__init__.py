from .account_switch import (
    AccountSwitchPageError,
    SwitchableAccount,
    extract_switchable_accounts,
    require_exact_switchable_account,
)
from .detector import PageObservation, detect_page
from .profile import ProfileIdentityError, extract_profile_identity
from .specs import PAGE_SPECS, PageSpec, page_spec

__all__ = [
    "PAGE_SPECS",
    "AccountSwitchPageError",
    "PageObservation",
    "PageSpec",
    "ProfileIdentityError",
    "SwitchableAccount",
    "detect_page",
    "extract_profile_identity",
    "extract_switchable_accounts",
    "page_spec",
    "require_exact_switchable_account",
]
