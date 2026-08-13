from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class EvidenceMode(StrEnum):
    OFF = "off"
    METADATA = "metadata"


@dataclass(frozen=True, slots=True)
class AppPaths:
    root: Path

    @classmethod
    def from_environment(cls, environment: Mapping[str, str] | None = None) -> AppPaths:
        values = os.environ if environment is None else environment
        base = values.get("LOCALAPPDATA", "").strip()
        if not base:
            raise RuntimeError("LOCALAPPDATA is required; runtime data must not fall back to the source repository")
        return cls(Path(base) / "XhsMobileAutomation")

    @property
    def runs(self) -> Path:
        return self.root / "runs"

    @property
    def device_state(self) -> Path:
        return self.root / "device-state"

    @property
    def screenshots(self) -> Path:
        return self.root / "screenshots"
