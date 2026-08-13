from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from xhs_mobile.device import DeviceInventory, ScreenshotCapture
from xhs_mobile.infrastructure import AdbScreenshotCapture, load_account_registry
from xhs_mobile.infrastructure.adb_inventory import AdbDeviceInventory, require_device
from xhs_mobile.infrastructure.uiautomator import UiautomatorSession
from xhs_mobile.pages import detect_page, extract_profile_identity
from xhs_mobile.perception import UiDocument
from xhs_mobile.storage import AppPaths
from xhs_mobile.workflows import PrepareCommentRequest, build_prepare_comment_plan


def automation_capabilities() -> dict[str, Any]:
    return {
        "device_backend": "uiautomator2",
        "device_discovery": "adbutils",
        "package": "com.xingin.xhs",
        "operations": [
            "wake",
            "launch_app",
            "stop_app",
            "wait_app",
            "press_key",
            "tap_coordinate",
            "swipe",
            "wait_element",
            "read_element",
            "tap_element",
            "clear_element",
            "set_element_text",
            "read_hierarchy",
            "capture_screenshot_adb",
        ],
        "semantic_locator_resolution": True,
        "preparation_executor": True,
        "single_video_streaming_orchestrator": True,
        "streaming_cli_available": False,
        "automatic_publish": False,
        "structural_locators_require_calibration": True,
        "screenshot_retention_default": "off",
    }


def list_devices(inventory: DeviceInventory | None = None) -> dict[str, Any]:
    selected_inventory = inventory or AdbDeviceInventory()
    devices = selected_inventory.list()
    return {
        "read_only": True,
        "devices": [asdict(item) for item in devices],
        "count": len(devices),
        "evidence_saved": False,
    }


def inspect_device(serial: str, inventory: DeviceInventory | None = None, connector=None) -> dict[str, Any]:
    selected_inventory = inventory or AdbDeviceInventory()
    record = require_device(selected_inventory.list(), serial)
    session = UiautomatorSession.connect(record.serial, connector=connector)
    info = session.info()
    document = UiDocument.parse(session.hierarchy())
    observation = detect_page(info.current_activity, document)
    return {
        "read_only": True,
        "selected_device": asdict(record),
        "device": asdict(info),
        "page": observation.page.value,
        "risk": observation.risk.value,
        "blocked": observation.blocked,
        "signals": list(observation.signals),
        "evidence_saved": False,
    }


def inspect_account_identity(
    serial: str,
    accounts_file: Path,
    inventory: DeviceInventory | None = None,
    connector=None,
) -> dict[str, Any]:
    selected_inventory = inventory or AdbDeviceInventory()
    record = require_device(selected_inventory.list(), serial)
    session = UiautomatorSession.connect(record.serial, connector=connector)
    info = session.info()
    document = UiDocument.parse(session.hierarchy())
    observation = detect_page(info.current_activity, document)
    if observation.blocked:
        raise RuntimeError(f"blocked risk state: {observation.risk.value}")
    if observation.page.value != "profile":
        raise RuntimeError(f"profile page is not active: {observation.page.value}")
    identity = extract_profile_identity(document)
    registry = load_account_registry(accounts_file)
    matches = tuple(
        profile.account_ref
        for profile in registry.profiles
        if profile.expected_nickname == identity.nickname and profile.expected_xhs_id == identity.xhs_id
    )
    return {
        "read_only": True,
        "nickname": identity.nickname,
        "xhs_id": identity.xhs_id,
        "account_ref": matches[0] if len(matches) == 1 else None,
        "identity_confirmed": len(matches) == 1,
        "risk": observation.risk.value,
        "evidence_saved": False,
    }


def capture_screen(
    serial: str,
    *,
    explicit_evidence: bool,
    inventory: DeviceInventory | None = None,
    capture: ScreenshotCapture | None = None,
    paths: AppPaths | None = None,
) -> dict[str, Any]:
    if not explicit_evidence:
        raise PermissionError("screenshot retention requires --save-evidence")
    selected_inventory = inventory or AdbDeviceInventory()
    record = require_device(selected_inventory.list(), serial)
    frame = (capture or AdbScreenshotCapture()).capture(record.serial)
    selected_paths = paths or AppPaths.from_environment()
    selected_paths.screenshots.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    target = selected_paths.screenshots / f"screen_{timestamp}_{uuid4().hex[:8]}.png"
    target.write_bytes(frame.png)
    return {
        "read_only": True,
        "selected_device": asdict(record),
        "width": frame.width,
        "height": frame.height,
        "sha256": hashlib.sha256(frame.png).hexdigest(),
        "evidence_saved": True,
        "evidence_path": str(target.resolve()),
        "retention_notice": "Screenshot contains device-visible content; delete it after review when no longer needed.",
    }


def plan_comment(account: str, note_id: str, comment_file: Path, image_slot: int | None = None) -> dict[str, Any]:
    comment_text = comment_file.read_text(encoding="utf-8")
    request = PrepareCommentRequest(
        account_ref=account,
        note_id=note_id,
        comment_text=comment_text,
        image_slot=image_slot,
    )
    return build_prepare_comment_plan(request).to_safe_dict()


def main() -> None:
    parser = argparse.ArgumentParser(prog="xhs-mobile")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("capabilities", help="Show the locally integrated Android automation capabilities")
    subparsers.add_parser("devices", help="List Android devices through adbutils without selecting one")
    inspect_parser = subparsers.add_parser("inspect", help="Read current Android/XHS state without saving evidence")
    inspect_parser.add_argument("--serial", required=True, help="Explicit Android serial")
    screenshot_parser = subparsers.add_parser(
        "capture-screen",
        help="Capture the current display through ADB into the protected runtime directory",
    )
    screenshot_parser.add_argument("--serial", required=True, help="Explicit Android serial")
    screenshot_parser.add_argument(
        "--save-evidence",
        action="store_true",
        help="Explicitly allow saving the screenshot under LOCALAPPDATA",
    )
    identity_parser = subparsers.add_parser("account-identity", help="Read and match the active mobile account")
    identity_parser.add_argument("--serial", required=True, help="Explicit Android serial")
    identity_parser.add_argument(
        "--accounts-file",
        type=Path,
        default=Path("config/accounts.toml"),
        help="Project-owned account registry TOML",
    )
    plan_parser = subparsers.add_parser("plan-comment", help="Build an offline, redacted comment preparation plan")
    plan_parser.add_argument("--account", required=True, help="Expected account reference, for example ACC02")
    plan_parser.add_argument("--note-id", required=True, help="Expected Xiaohongshu note identifier")
    plan_parser.add_argument("--comment-file", required=True, type=Path, help="UTF-8 comment file; source text is not output")
    plan_parser.add_argument("--image-slot", type=int, help="1-based slot in the xhscomment album (1-9)")
    args = parser.parse_args()
    try:
        if args.command == "capabilities":
            result = automation_capabilities()
        elif args.command == "devices":
            result = list_devices()
        elif args.command == "inspect":
            result = inspect_device(args.serial)
        elif args.command == "capture-screen":
            result = capture_screen(args.serial, explicit_evidence=args.save_evidence)
        elif args.command == "account-identity":
            result = inspect_account_identity(args.serial, args.accounts_file)
        else:
            result = plan_comment(args.account, args.note_id, args.comment_file, args.image_slot)
    except (OSError, RuntimeError, UnicodeError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\n")
    # ASCII-safe JSON avoids PowerShell 5.x transcoding Chinese output.
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
