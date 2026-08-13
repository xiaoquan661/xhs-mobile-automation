from pathlib import Path

import pytest

from xhs_mobile.domain import AccountObservation, AccountProfile, AccountRegistry
from xhs_mobile.infrastructure import load_account_registry
from xhs_mobile.safety import evaluate_account_identity


def test_project_account_registry_contains_confirmed_identities() -> None:
    registry = load_account_registry(Path("config/accounts.toml"))
    assert registry.get("ACC01").expected_nickname == "凌琳"
    assert registry.get("ACC02").expected_xhs_id == "95611443906"
    assert registry.get("ACC03").expected_nickname == "学远"
    with pytest.raises(KeyError, match="unknown account_ref"):
        registry.get("ACC04")


def test_account_registry_rejects_duplicate_stable_id() -> None:
    profiles = (
        AccountProfile("ACC01", "first", "123"),
        AccountProfile("ACC02", "second", "123"),
    )
    with pytest.raises(ValueError, match="duplicate expected_xhs_id"):
        AccountRegistry(profiles)


def test_identity_requires_both_nickname_and_xhs_id() -> None:
    expected = AccountProfile("ACC02", "expected", "49214027540")
    assert evaluate_account_identity(expected, AccountObservation("expected", "49214027540")).allowed is True

    nickname_mismatch = evaluate_account_identity(expected, AccountObservation("changed", "49214027540"))
    assert nickname_mismatch.allowed is False
    assert nickname_mismatch.reasons == ("account nickname mismatch",)

    id_mismatch = evaluate_account_identity(expected, AccountObservation("expected", "00000000000"))
    assert id_mismatch.allowed is False
    assert id_mismatch.reasons == ("account xhs id mismatch",)
