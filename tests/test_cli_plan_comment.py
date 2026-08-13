import json

from xhs_mobile.cli import plan_comment


def test_cli_plan_reads_utf8_and_returns_only_redacted_plan(tmp_path) -> None:
    source = "sensitive CLI comment"
    comment_file = tmp_path / "comment.txt"
    comment_file.write_text(source, encoding="utf-8")
    result = plan_comment("ACC02", "note-001", comment_file, image_slot=1)
    serialized = json.dumps(result, ensure_ascii=False)
    assert source not in serialized
    assert result["dry_run"] is True
    assert result["executable"] is False
    assert result["actions"][-1]["kind"] == "stop_for_confirmation"
