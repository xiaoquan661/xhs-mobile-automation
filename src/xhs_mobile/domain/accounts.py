from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AccountProfile:
    account_ref: str
    expected_nickname: str
    expected_xhs_id: str

    def __post_init__(self) -> None:
        values = {
            "account_ref": self.account_ref,
            "expected_nickname": self.expected_nickname,
            "expected_xhs_id": self.expected_xhs_id,
        }
        for name, value in values.items():
            if not value.strip():
                raise ValueError(f"{name} must not be blank")
        if not self.expected_xhs_id.strip().isdigit():
            raise ValueError("expected_xhs_id must contain digits only")


@dataclass(frozen=True, slots=True)
class AccountObservation:
    nickname: str
    xhs_id: str


class AccountRegistry:
    def __init__(self, profiles: tuple[AccountProfile, ...]) -> None:
        if not profiles:
            raise ValueError("account registry must not be empty")
        by_ref: dict[str, AccountProfile] = {}
        xhs_ids: set[str] = set()
        for profile in profiles:
            key = profile.account_ref.strip().upper()
            if key in by_ref:
                raise ValueError(f"duplicate account_ref: {key}")
            xhs_id = profile.expected_xhs_id.strip()
            if xhs_id in xhs_ids:
                raise ValueError(f"duplicate expected_xhs_id: {xhs_id}")
            by_ref[key] = profile
            xhs_ids.add(xhs_id)
        self._by_ref = by_ref

    @property
    def profiles(self) -> tuple[AccountProfile, ...]:
        return tuple(self._by_ref.values())

    def get(self, account_ref: str) -> AccountProfile:
        key = account_ref.strip().upper()
        try:
            return self._by_ref[key]
        except KeyError as exc:
            raise KeyError(f"unknown account_ref: {account_ref}") from exc
