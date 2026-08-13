from xhs_mobile.cli import automation_capabilities


def test_capabilities_report_uiautomator2_and_no_automatic_publish() -> None:
    result = automation_capabilities()
    assert result["device_backend"] == "uiautomator2"
    assert "set_element_text" in result["operations"]
    assert "capture_screenshot_adb" in result["operations"]
    assert result["preparation_executor"] is True
    assert result["single_video_streaming_orchestrator"] is True
    assert result["streaming_cli_available"] is False
    assert result["automatic_publish"] is False
    assert result["screenshot_retention_default"] == "off"
