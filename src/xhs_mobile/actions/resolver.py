from __future__ import annotations

from collections.abc import Mapping

from xhs_mobile.actions.models import Locator, LocatorKind
from xhs_mobile.device import UiQuery


class LocatorResolutionError(RuntimeError):
    pass


class LocatorResolver:
    """Translate semantic locators into uiautomator2-neutral UI queries."""

    def __init__(self, structural_queries: Mapping[str, UiQuery] | None = None) -> None:
        self._structural_queries = dict(structural_queries or {})

    def resolve(self, locator: Locator) -> UiQuery:
        if locator.strategy is LocatorKind.TEXT_EXACT:
            return UiQuery(text=locator.value)
        if locator.strategy is LocatorKind.TEXT_CONTAINS:
            return UiQuery(text_contains=locator.value)
        if locator.strategy is LocatorKind.CLASS_NAME:
            return UiQuery(class_name=locator.value)
        if locator.strategy is LocatorKind.RESOURCE_ID:
            return UiQuery(resource_id=locator.value)
        if locator.strategy is LocatorKind.DESCRIPTION_EXACT:
            return UiQuery(description=locator.value)
        if locator.strategy is LocatorKind.DESCRIPTION_CONTAINS:
            return UiQuery(description_contains=locator.value)
        if locator.strategy is LocatorKind.STRUCTURAL:
            try:
                return self._structural_queries[locator.value]
            except KeyError as exc:
                raise LocatorResolutionError(
                    f"structural locator requires device calibration: {locator.value}"
                ) from exc
        raise LocatorResolutionError(f"unsupported locator strategy: {locator.strategy}")

    def with_structural(self, key: str, query: UiQuery) -> LocatorResolver:
        values = dict(self._structural_queries)
        values[key] = query
        return LocatorResolver(values)
