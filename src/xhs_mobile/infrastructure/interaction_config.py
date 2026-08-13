from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from xhs_mobile.domain import NextVideoStrategy, StreamingBatchConfig


def load_streaming_batch_config(path: Path) -> StreamingBatchConfig:
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"invalid interaction configuration TOML: {exc}") from exc
    raw = document.get("streaming")
    if not isinstance(raw, dict):
        raise ValueError("interaction configuration requires a [streaming] table")
    return StreamingBatchConfig(
        target_count=_integer(raw, "target_count"),
        initial_swipes_min=_integer(raw, "initial_swipes_min"),
        initial_swipes_max=_integer(raw, "initial_swipes_max"),
        interval_seconds_min=_number(raw, "interval_seconds_min"),
        interval_seconds_max=_number(raw, "interval_seconds_max"),
        next_video_strategy=_next_video_strategy(raw),
    )


def _integer(values: dict[str, Any], key: str) -> int:
    value = values.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"streaming.{key} must be an integer")
    return value


def _number(values: dict[str, Any], key: str) -> float:
    value = values.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"streaming.{key} must be a number")
    return float(value)


def _next_video_strategy(values: dict[str, Any]) -> NextVideoStrategy:
    value = values.get("next_video_strategy")
    if not isinstance(value, str):
        raise ValueError("streaming.next_video_strategy must be a string")
    try:
        return NextVideoStrategy(value.strip())
    except ValueError as exc:
        choices = ", ".join(item.value for item in NextVideoStrategy)
        raise ValueError(f"streaming.next_video_strategy must be one of: {choices}") from exc
