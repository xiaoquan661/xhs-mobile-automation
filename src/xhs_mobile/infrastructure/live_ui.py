from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic, sleep

from xhs_mobile.device import DeviceSession
from xhs_mobile.domain import PageKind
from xhs_mobile.pages import PageObservation, detect_page
from xhs_mobile.perception import UiDocument, UiNode

Clock = Callable[[], float]
Sleeper = Callable[[float], None]


@dataclass(frozen=True, slots=True)
class AndroidUiSnapshot:
    activity: str
    page: PageObservation
    document: UiDocument


class LiveUiError(RuntimeError):
    pass


class LiveUiRiskError(LiveUiError):
    pass


class LiveUiTimeoutError(LiveUiError):
    pass


def capture_snapshot(session: DeviceSession) -> AndroidUiSnapshot:
    info = session.info()
    document = UiDocument.parse(session.hierarchy())
    return AndroidUiSnapshot(
        activity=info.current_activity,
        page=detect_page(info.current_activity, document),
        document=document,
    )


def wait_for_page(
    session: DeviceSession,
    expected: PageKind,
    *,
    timeout: float = 10.0,
    poll_interval: float = 0.5,
    stable_reads: int = 1,
    clock: Clock = monotonic,
    sleeper: Sleeper = sleep,
) -> AndroidUiSnapshot:
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if poll_interval <= 0:
        raise ValueError("poll_interval must be positive")
    if stable_reads < 1:
        raise ValueError("stable_reads must be positive")

    deadline = clock() + timeout
    consecutive = 0
    last = capture_snapshot(session)
    while True:
        if last.page.blocked:
            raise LiveUiRiskError(f"blocked risk state: {last.page.risk.value}")
        if last.page.page is expected:
            consecutive += 1
            if consecutive >= stable_reads:
                return last
        else:
            consecutive = 0
        if clock() >= deadline:
            raise LiveUiTimeoutError(
                f"page did not become {expected.value}: observed {last.page.page.value}"
            )
        sleeper(poll_interval)
        last = capture_snapshot(session)


def node_center(node: UiNode) -> tuple[int, int]:
    if node.bounds is None:
        raise LiveUiError("UI node has no usable bounds")
    left, top, right, bottom = node.bounds
    return ((left + right) // 2, (top + bottom) // 2)


def clickable_targets_for_label(
    document: UiDocument,
    value: str,
    *,
    use_description: bool = False,
) -> tuple[UiNode, ...]:
    labels = tuple(
        node
        for node in document.nodes
        if (node.description if use_description else node.text) == value and node.bounds is not None
    )
    targets: dict[tuple[int, int, int, int], UiNode] = {}
    for label in labels:
        candidates = tuple(
            node
            for node in document.nodes
            if node.clickable and node.enabled and _contains(node.bounds, label.bounds)
        )
        if label.clickable and label.enabled:
            candidates = (*candidates, label)
        if candidates:
            selected = min(candidates, key=lambda node: _area(node.bounds))
            if selected.bounds is not None:
                targets[selected.bounds] = selected
    return tuple(targets.values())


def require_unique_clickable_label(
    document: UiDocument,
    value: str,
    *,
    use_description: bool = False,
) -> UiNode:
    targets = clickable_targets_for_label(document, value, use_description=use_description)
    if len(targets) != 1:
        kind = "description" if use_description else "text"
        raise LiveUiError(f"expected one clickable {kind} {value!r}, observed {len(targets)}")
    return targets[0]


def _contains(
    outer: tuple[int, int, int, int] | None,
    inner: tuple[int, int, int, int] | None,
) -> bool:
    if outer is None or inner is None:
        return False
    return outer[0] <= inner[0] and outer[1] <= inner[1] and outer[2] >= inner[2] and outer[3] >= inner[3]


def _area(bounds: tuple[int, int, int, int] | None) -> int:
    if bounds is None:
        return 2**63 - 1
    return (bounds[2] - bounds[0]) * (bounds[3] - bounds[1])
