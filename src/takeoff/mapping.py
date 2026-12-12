"""Load and validate mapping.yaml: which layers or blocks are which items."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

MEASURE_UNITS = {"length": "m", "area": "m2", "count": "ea"}


@dataclass
class Item:
    name: str
    measure: str  # length | area | count
    unit: str  # m | m2 | ea
    layer: str | None = None
    block: str | None = None
    waste: float = 0.0  # 0.05 means add 5 %
    rate: float | None = None


@dataclass
class Mapping:
    items: list[Item]
    alignment_layer: str | None = None
    start_chainage: str = "0+000"
    rate_note: str | None = None

    def items_for_layer(self, layer: str) -> list[Item]:
        return [i for i in self.items if i.block is None and i.layer == layer]

    def items_for_block(self, block: str, layer: str) -> list[Item]:
        return [i for i in self.items if i.block == block and i.layer in (None, layer)]


def parse_mapping(data: dict) -> Mapping:
    items = []
    names = set()
    for raw in data.get("items", []):
        item = Item(
            name=str(raw["name"]),
            measure=raw["measure"],
            unit=raw.get("unit", MEASURE_UNITS.get(raw["measure"], "")),
            layer=raw.get("layer"),
            block=raw.get("block"),
            waste=float(raw.get("waste", 0.0)),
            rate=None if raw.get("rate") is None else float(raw["rate"]),
        )
        if item.measure not in MEASURE_UNITS:
            raise ValueError(f"{item.name}: measure must be one of {list(MEASURE_UNITS)}")
        if item.unit != MEASURE_UNITS[item.measure]:
            raise ValueError(
                f"{item.name}: unit '{item.unit}' does not fit measure '{item.measure}' "
                f"(expected {MEASURE_UNITS[item.measure]})"
            )
        if item.layer is None and item.block is None:
            raise ValueError(f"{item.name}: give a layer, a block, or both")
        if item.block is not None and item.measure != "count":
            raise ValueError(f"{item.name}: block items can only be counted")
        if not 0 <= item.waste < 1:
            raise ValueError(f"{item.name}: waste is a fraction, e.g. 0.05 for 5 %")
        if item.name in names:
            raise ValueError(f"duplicate item name '{item.name}'")
        names.add(item.name)
        items.append(item)
    if not items:
        raise ValueError("mapping has no items")
    align = data.get("alignment") or {}
    return Mapping(
        items=items,
        alignment_layer=align.get("layer"),
        start_chainage=str(align.get("start", "0+000")),
        rate_note=data.get("rate_note"),
    )


def load_mapping(path: str | Path) -> Mapping:
    with open(path, encoding="utf-8") as f:
        return parse_mapping(yaml.safe_load(f))
