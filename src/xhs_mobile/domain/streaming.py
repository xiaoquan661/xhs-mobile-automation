from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class NextVideoStrategy(StrEnum):
    DETAIL_FEED = "detail_feed"
    HOME_RESTART = "home_restart"


@dataclass(frozen=True, slots=True)
class StreamingBatchConfig:
    target_count: int = 3
    initial_swipes_min: int = 1
    initial_swipes_max: int = 4
    interval_seconds_min: float = 8.0
    interval_seconds_max: float = 15.0
    next_video_strategy: NextVideoStrategy = NextVideoStrategy.HOME_RESTART

    def __post_init__(self) -> None:
        if self.target_count <= 0:
            raise ValueError("target_count must be positive")
        if self.initial_swipes_min < 0:
            raise ValueError("initial_swipes_min must not be negative")
        if self.initial_swipes_max < self.initial_swipes_min:
            raise ValueError("initial swipe range is invalid")
        if self.interval_seconds_min < 0:
            raise ValueError("interval_seconds_min must not be negative")
        if self.interval_seconds_max < self.interval_seconds_min:
            raise ValueError("interval range is invalid")
        if not isinstance(self.next_video_strategy, NextVideoStrategy):
            raise ValueError("next_video_strategy must be a NextVideoStrategy")
