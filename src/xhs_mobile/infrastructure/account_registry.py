from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from xhs_mobile.domain import AccountProfile, AccountRegistry


def load_account_registry(path: Path) -> AccountRegistry:
    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"invalid account registry TOML: {exc}") from exc
    raw_accounts = document.get("accounts")
    if not isinstance(raw_accounts, list):
        raise ValueError("account registry requires [[accounts]] entries")
    profiles = tuple(_parse_profile(item, index) for index, item in enumerate(raw_accounts, start=1))
    return AccountRegistry(profiles)


def _parse_profile(value: Any, index: int) -> AccountProfile:
    if not isinstance(value, dict):
        raise ValueError(f"accounts entry {index} must be a TOML table")
    required = ("account_ref", "expected_nickname", "expected_xhs_id")
    missing = tuple(name for name in required if name not in value)
    if missing:
        raise ValueError(f"accounts entry {index} is missing: {', '.join(missing)}")
    return AccountProfile(
        account_ref=str(value["account_ref"]).strip(),
        expected_nickname=str(value["expected_nickname"]).strip(),
        expected_xhs_id=str(value["expected_xhs_id"]).strip(),
    )
