from pathlib import Path

import pytest

from xhs_mobile.storage import AppPaths


def test_runtime_data_is_outside_repository() -> None:
    paths = AppPaths.from_environment({"LOCALAPPDATA": r"C:\Users\tester\AppData\Local"})
    assert paths.root == Path(r"C:\Users\tester\AppData\Local") / "XhsMobileAutomation"
    assert paths.runs == paths.root / "runs"
    assert paths.screenshots == paths.root / "screenshots"


def test_missing_local_app_data_does_not_fall_back_to_cwd() -> None:
    with pytest.raises(RuntimeError):
        AppPaths.from_environment({})
