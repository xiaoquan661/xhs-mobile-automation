from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UiNode:
    text: str
    description: str
    resource_id: str
    class_name: str
    bounds: tuple[int, int, int, int] | None
    clickable: bool
    enabled: bool
    selected: bool


def _bounds(value: str) -> tuple[int, int, int, int] | None:
    parts = value.replace("][", ",").strip("[]").split(",")
    if len(parts) != 4:
        return None
    try:
        left, top, right, bottom = (int(item) for item in parts)
    except ValueError:
        return None
    return (left, top, right, bottom) if right > left and bottom > top else None


class UiDocument:
    def __init__(self, nodes: tuple[UiNode, ...]) -> None:
        self.nodes = nodes

    @classmethod
    def parse(cls, xml: str) -> UiDocument:
        try:
            root = ET.fromstring(xml)
        except ET.ParseError as exc:
            raise ValueError(f"Invalid Android UI XML: {exc}") from exc
        nodes = tuple(
            UiNode(
                text=element.attrib.get("text", "").strip(),
                description=element.attrib.get("content-desc", "").strip(),
                resource_id=element.attrib.get("resource-id", ""),
                class_name=element.attrib.get("class", ""),
                bounds=_bounds(element.attrib.get("bounds", "")),
                clickable=element.attrib.get("clickable", "false") == "true",
                enabled=element.attrib.get("enabled", "true") == "true",
                selected=element.attrib.get("selected", "false") == "true",
            )
            for element in root.iter("node")
        )
        return cls(nodes)

    def labels(self) -> tuple[str, ...]:
        seen: set[str] = set()
        labels: list[str] = []
        for node in self.nodes:
            for value in (node.text, node.description):
                if value and value not in seen:
                    seen.add(value)
                    labels.append(value)
        return tuple(labels)

    def contains(self, value: str) -> bool:
        return any(value in label for label in self.labels())

