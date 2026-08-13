from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LikeObservation:
    selected: bool | None
    count: int | None

    def confirms_like_after(self, baseline: LikeObservation) -> bool:
        if self.selected is True and baseline.selected is not True:
            return True
        return self.count is not None and baseline.count is not None and self.count == baseline.count + 1

    def confirms_no_change_after(self, baseline: LikeObservation) -> bool:
        return (
            self.selected is False
            and baseline.selected is False
            and self.count is not None
            and baseline.count is not None
            and self.count == baseline.count
        )


@dataclass(frozen=True, slots=True)
class CommentSubmissionObservation:
    editor_open: bool
    comment_count: int | None
    comment_visible: bool
    failure_signal: str | None = None
