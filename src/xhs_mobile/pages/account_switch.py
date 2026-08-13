from __future__ import annotations

import re
from dataclasses import dataclass

from xhs_mobile.perception import UiDocument, UiNode

_XHS_ID = re.compile(r"^小红书号\s*[：:]\s*(\d+)$")


@dataclass(frozen=True, slots=True)
class SwitchableAccount:
    nickname: str
    xhs_id: str
    bounds: tuple[int, int, int, int] | None

    @property
    def selectable(self) -> bool:
        return self.bounds is not None

    @property
    def center(self) -> tuple[int, int]:
        if self.bounds is None:
            raise RuntimeError("account row is not selectable")
        left, top, right, bottom = self.bounds
        return ((left + right) // 2, (top + bottom) // 2)


class AccountSwitchPageError(RuntimeError):
    pass


def extract_switchable_accounts(document: UiDocument) -> tuple[SwitchableAccount, ...]:
    accounts: list[SwitchableAccount] = []
    seen_ids: set[str] = set()
    for id_node in document.nodes:
        match = _XHS_ID.match(id_node.text)
        if match is None or id_node.bounds is None:
            continue
        xhs_id = match.group(1)
        if xhs_id in seen_ids:
            raise AccountSwitchPageError(f"duplicate XHS ID on account switch page: {xhs_id}")
        nickname_node = _nickname_above(document, id_node)
        row = _smallest_clickable_container(document, nickname_node, id_node)
        accounts.append(SwitchableAccount(nickname_node.text.strip(), xhs_id, row.bounds if row else None))
        seen_ids.add(xhs_id)
    if not accounts:
        raise AccountSwitchPageError("account switch page contains no account identities")
    return tuple(accounts)


def require_exact_switchable_account(
    document: UiDocument,
    *,
    nickname: str,
    xhs_id: str,
) -> SwitchableAccount:
    matches = tuple(
        account
        for account in extract_switchable_accounts(document)
        if account.nickname.strip() == nickname.strip() and account.xhs_id.strip() == xhs_id.strip()
    )
    if len(matches) != 1:
        raise AccountSwitchPageError(f"expected one exact switchable account, observed {len(matches)}")
    if not matches[0].selectable:
        raise AccountSwitchPageError("exact account is present but is not selectable")
    return matches[0]


def _nickname_above(document: UiDocument, id_node: UiNode) -> UiNode:
    assert id_node.bounds is not None
    candidates = tuple(
        node
        for node in document.nodes
        if node.text.strip()
        and node.bounds is not None
        and node.bounds[3] <= id_node.bounds[1]
        and id_node.bounds[1] - node.bounds[3] <= 80
        and _horizontal_overlap(node.bounds, id_node.bounds)
        and _XHS_ID.match(node.text) is None
    )
    if not candidates:
        raise AccountSwitchPageError(f"nickname is missing above XHS ID {id_node.text!r}")
    return max(candidates, key=lambda node: node.bounds[3] if node.bounds else -1)


def _smallest_clickable_container(document: UiDocument, first: UiNode, second: UiNode) -> UiNode | None:
    candidates = tuple(
        node
        for node in document.nodes
        if node.clickable
        and node.enabled
        and _contains(node.bounds, first.bounds)
        and _contains(node.bounds, second.bounds)
    )
    return min(candidates, key=lambda node: _area(node.bounds), default=None)


def _contains(
    outer: tuple[int, int, int, int] | None,
    inner: tuple[int, int, int, int] | None,
) -> bool:
    return bool(
        outer
        and inner
        and outer[0] <= inner[0]
        and outer[1] <= inner[1]
        and outer[2] >= inner[2]
        and outer[3] >= inner[3]
    )


def _horizontal_overlap(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> bool:
    return min(first[2], second[2]) > max(first[0], second[0])


def _area(bounds: tuple[int, int, int, int] | None) -> int:
    if bounds is None:
        return 2**63 - 1
    return (bounds[2] - bounds[0]) * (bounds[3] - bounds[1])
