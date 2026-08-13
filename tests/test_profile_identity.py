import pytest

from xhs_mobile.pages import ProfileIdentityError, extract_profile_identity
from xhs_mobile.perception import UiDocument


def test_extract_profile_identity_uses_avatar_description_and_xhs_id() -> None:
    document = UiDocument.parse(
        '<hierarchy>'
        '<node text="" content-desc="头像,学远" />'
        '<node text="小红书号：95448568117" content-desc="" />'
        '</hierarchy>'
    )
    identity = extract_profile_identity(document)
    assert identity.nickname == "学远"
    assert identity.xhs_id == "95448568117"


def test_extract_profile_identity_rejects_ambiguous_identity() -> None:
    document = UiDocument.parse(
        '<hierarchy>'
        '<node text="" content-desc="头像,first" />'
        '<node text="" content-desc="头像,second" />'
        '<node text="小红书号：123" content-desc="" />'
        '</hierarchy>'
    )
    with pytest.raises(ProfileIdentityError, match="profile nickname"):
        extract_profile_identity(document)
