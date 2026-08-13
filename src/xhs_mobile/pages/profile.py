from __future__ import annotations

import re

from xhs_mobile.domain import AccountObservation
from xhs_mobile.perception import UiDocument

_XHS_ID = re.compile(r"小红书号\s*[：:]\s*(\d+)")
_AVATAR_DESCRIPTION = re.compile(r"^头像\s*[,，]\s*(.+)$")


class ProfileIdentityError(RuntimeError):
    pass


def extract_profile_identity(document: UiDocument) -> AccountObservation:
    xhs_ids = {
        match.group(1)
        for label in document.labels()
        if (match := _XHS_ID.search(label)) is not None
    }
    nicknames = {
        match.group(1).strip()
        for node in document.nodes
        if (match := _AVATAR_DESCRIPTION.match(node.description)) is not None and match.group(1).strip()
    }
    if len(xhs_ids) != 1:
        raise ProfileIdentityError(f"expected exactly one XHS ID, observed {len(xhs_ids)}")
    if len(nicknames) != 1:
        raise ProfileIdentityError(f"expected exactly one profile nickname, observed {len(nicknames)}")
    return AccountObservation(nickname=next(iter(nicknames)), xhs_id=next(iter(xhs_ids)))
